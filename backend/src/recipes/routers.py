import asyncio
import time
from itertools import zip_longest
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from motor.motor_asyncio import AsyncIOMotorClient
from starlette import status
from bson import ObjectId, errors as bson_errors

from .models import Recipe
from .schemas import serialize_recipe, serialize_recipes
from ..database import get_db
from ..utils import convert_object_ids


router = APIRouter(
    prefix="/recipes",
    tags=["Recipes"],
)
collection = "recipes"

# The normalized 0-5 score written by the scraper's rating pipeline, stored inside the
# embedded rating document. It expresses where a recipe ranks within its own source, so
# ordering it against another source is meaningful; the star average users see lives in
# "sourceRating" and is never sorted on.
SCORE_FIELD = "rating.rating"

# Tag references live under "tags"; a few legacy documents use "tagIds" instead.
TAG_FIELDS = ("tags", "tagIds")

# Recommendation slots to fill per request.
RECOMMENDATION_SIZE = 8

# Largest number of recommendations one request may ask for; a scrolling feed fetches
# a couple of pages ahead in one go.
MAX_RECOMMENDATION_COUNT = 24

# Fields a recommendation card renders. Recommendations skip the ingredient groups and
# instructions a full recipe carries, which make up most of a document's size.
RECOMMENDATION_PROJECTION = {
    field: 1 for field in (
        "title", "rating", "sourceRating", "sourceRatingVotes", "previewImageUrlTemplate",
        "sourceUrl", "tags", "tagIds", "source", "difficulty",
    )
}

# How long the list of distinct sources is reused before it is read again. Sources only
# appear when a new site is scraped, while recommendations ask for them on every request.
SOURCES_CACHE_SECONDS = 600

_sources_cache: Dict[str, Any] = {"sources": None, "expires": 0.0}

# Recipes drawn at random from the whole collection before any filter is applied. A
# leading "$sample" reads random documents directly and costs milliseconds, whereas a
# "$sample" after a "$match" must shuffle every matching recipe of a source - hundreds
# of thousands with the default filters. A thousand draws hold enough matches for a
# page under all but very narrow filters; a source left short is sampled exactly.
SAMPLE_FIRST_SIZE = 1000

# Fields holding ObjectId references that arrive from clients as strings.
OBJECT_ID_FIELDS = [
    "tags",
    "tagIds",
    "userId",
    "ingredientGroups.ingredients.ingredientId",
    "ingredientGroups.ingredients.unitId",
]


def prepare_recipe_document(recipe: Recipe) -> Dict[str, Any]:
    """
    Turn an incoming recipe into the document shape used by the collection.

    ObjectId references are converted from their string form, and the rating the client
    supplies is stored as ``sourceRating`` - both name the same thing, the raw star
    average. An explicit ``sourceRating`` wins when a client sends both.

    The embedded ``rating`` document is deliberately not written: it holds the
    normalized score that only the scraper's rating pipeline can compute, and a client
    value placed there would order the recipe against a scale it was never measured on.

    :param recipe: Recipe model received from the client
    :returns: Document ready to be written to MongoDB
    """
    recipe_dict = convert_object_ids(recipe.model_dump(), OBJECT_ID_FIELDS)
    rating = recipe_dict.pop("rating", None)
    if recipe_dict.get("sourceRating") is None and isinstance(rating, (int, float)) \
            and not isinstance(rating, bool):
        recipe_dict["sourceRating"] = float(rating)
    return recipe_dict


def clear_sources_cache() -> None:
    """
    Forget the stored list of sources so the next lookup reads it from the database.
    """
    _sources_cache["sources"] = None
    _sources_cache["expires"] = 0.0


async def get_sources(db: AsyncIOMotorClient) -> List[str]:
    """
    List the distinct, non-empty sources, reusing a recent lookup when there is one.

    :param db: Database connection
    :returns: Source names in the order the database returned them
    """
    now = time.monotonic()
    if _sources_cache["sources"] is None or now >= _sources_cache["expires"]:
        _sources_cache["sources"] = [
            source for source in await db[collection].distinct("source") if source
        ]
        _sources_cache["expires"] = now + SOURCES_CACHE_SECONDS
    return list(_sources_cache["sources"])


def parse_object_ids(ids: Optional[str]) -> List[ObjectId]:
    """
    Turn a comma-separated list of ids into ObjectIds, dropping any that do not parse.

    :param ids: Comma-separated ids, or None
    :returns: The ids that parsed, in the order given
    """
    if not ids:
        return []
    return [
        ObjectId(part) for part in (piece.strip() for piece in ids.split(","))
        if part and ObjectId.is_valid(part)
    ]


def parse_tag_ids(tag_ids: Optional[str]) -> List[ObjectId]:
    """
    Turn a comma-separated list of tag ids into ObjectIds.

    Ids that are not valid ObjectIds are dropped rather than raised on: the value comes
    from a saved filter that may outlive the tag it names, and rejecting the whole
    request would leave the user unable to load recommendations at all.

    :param tag_ids: Comma-separated tag ids, or None
    :returns: The ids that parsed, in the order given
    """
    return parse_object_ids(tag_ids)


def build_recommendation_filter(
        exclude_ids: List[ObjectId],
        min_score: Optional[float],
        min_votes: Optional[int],
        max_votes: Optional[int],
        has_image: Optional[bool],
        tag_ids: Optional[str],
        difficulty: Optional[str],
        exclude_tag_ids: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Build the MongoDB filter selecting the recipes a recommendation may be drawn from.

    :param exclude_ids: Recipe ids that must not be drawn, such as locked or shown ones
    :param min_score: Minimum normalized score, where 4.0 keeps the top 20% of a source
    :param min_votes: Minimum number of votes backing the star average
    :param max_votes: Maximum number of votes backing the star average
    :param has_image: Only include recipes carrying a preview image
    :param tag_ids: Comma-separated list of tag IDs to filter by
    :param difficulty: Comma-separated difficulty levels (1,2,3)
    :param exclude_tag_ids: Comma-separated list of tag IDs no recipe may carry
    :returns: Filter document, empty when nothing was restricted
    """
    filter_query: Dict[str, Any] = {}

    if exclude_ids:
        filter_query["_id"] = {"$nin": exclude_ids}

    # Recipes that were never scored have no score field and drop out here, which is
    # why the default is permissive rather than the top of the scale.
    if min_score is not None and min_score > 0:
        filter_query[SCORE_FIELD] = {"$gte": min_score}

    # Votes back the star average, so they are counted on the raw source field. Vote
    # weight is already folded into the score; this only exists to raise the floor.
    votes_filter: Dict[str, Any] = {}
    if min_votes is not None and min_votes > 0:
        votes_filter["$gte"] = min_votes
    if max_votes is not None:
        votes_filter["$lte"] = max_votes
    if votes_filter:
        filter_query["sourceRatingVotes"] = votes_filter

    if has_image:
        filter_query["previewImageUrlTemplate"] = {"$exists": True, "$nin": ["", None]}

    included_tags = parse_tag_ids(tag_ids)
    if included_tags:
        filter_query["$or"] = [{field: {"$in": included_tags}} for field in TAG_FIELDS]

    # "$nor" holds where "$or" cannot: inclusion already owns the "$or" key, and the two
    # sit side by side as separate top-level keys that must both hold. A recipe carrying
    # an excluded tag in either tag field fails every branch and drops out.
    excluded_tags = parse_tag_ids(exclude_tag_ids)
    if excluded_tags:
        filter_query["$nor"] = [{field: {"$in": excluded_tags}} for field in TAG_FIELDS]

    if difficulty:
        diff_levels = [
            int(level.strip()) for level in difficulty.split(",")
            if level.strip().isdigit() and 1 <= int(level.strip()) <= 3
        ]
        if diff_levels:
            filter_query["difficulty"] = {"$in": diff_levels}

    return filter_query


async def sample_recipes(db: AsyncIOMotorClient, filter_query: Dict[str, Any],
                         needed: int, sources: Optional[List[str]]) -> List[Dict[str, Any]]:
    """
    Draw random recipes, spread evenly over the sources that are in play.

    A single ``$sample`` over the whole collection returns recipes in proportion to how
    many each source contributes, so one site can take every slot of a page. Picking
    each source's recipes separately and interleaving them keeps the page mixed, and
    still fills every slot from the remaining sources when one of them runs short.

    Recipes are first picked from a random draw over the whole collection, which is
    fast; only a source the draw leaves short is sampled from all its matches.

    :param db: Database connection
    :param filter_query: Filter selecting eligible recipes
    :param needed: Number of recipes to return
    :param sources: Sources to draw from, or None to use every source in the collection
    :returns: Sampled recipe documents, at most ``needed`` of them
    """
    if needed <= 0:
        return []

    candidates = sources
    if candidates is None:
        candidates = await get_sources(db)

    async def sample(query: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Draw up to ``needed`` random recipes matching a query, trimmed to card fields.

        :param query: Filter selecting eligible recipes
        :returns: Sampled recipe documents
        """
        pipeline: List[Dict[str, Any]] = [{"$match": query}] if query else []
        pipeline.append({"$sample": {"size": needed}})
        pipeline.append({"$project": RECOMMENDATION_PROJECTION})
        return await db[collection].aggregate(pipeline).to_list(needed)

    if not candidates:
        return await sample(filter_query)

    # Fast path: filter a random draw from the whole collection. Each source keeps up
    # to a full page so that a source with too few matches can be covered by the others.
    drawn = await db[collection].aggregate([
        {"$sample": {"size": SAMPLE_FIRST_SIZE}},
        {"$match": {**filter_query, "source": {"$in": candidates}}},
        {"$project": RECOMMENDATION_PROJECTION},
    ]).to_list(None)

    by_source: Dict[str, List[Dict[str, Any]]] = {source: [] for source in candidates}
    seen_ids = set()
    for recipe in drawn:
        # A leading "$sample" may return the same document twice
        bucket = by_source.get(recipe.get("source"))
        if bucket is None or recipe["_id"] in seen_ids or len(bucket) >= needed:
            continue
        seen_ids.add(recipe["_id"])
        bucket.append(recipe)

    # Exact path for sources the draw left short: the filter is narrow, or the source
    # is small. These run side by side rather than as branches of one "$facet", which
    # cannot use an index and streams the whole collection into every branch.
    short = [source for source in candidates if len(by_source[source]) < needed]
    if short:
        resampled = await asyncio.gather(
            *(sample({**filter_query, "source": source}) for source in short)
        )
        by_source.update(zip(short, resampled))

    selected: List[Dict[str, Any]] = []
    for row in zip_longest(*(by_source[source] for source in candidates)):
        for recipe in row:
            if recipe is None:
                continue
            selected.append(recipe)
            if len(selected) == needed:
                return selected
    return selected


@router.get("/recommendations", status_code=status.HTTP_200_OK)
async def get_recipe_recommendations(
        db: AsyncIOMotorClient = Depends(get_db),
        locked_ids: Optional[str] = Query(None, description="Comma-separated list of locked recipe IDs"),
        count: int = Query(
            RECOMMENDATION_SIZE, ge=1, le=MAX_RECOMMENDATION_COUNT,
            description="Number of recommendations to return, locked ones included"
        ),
        exclude_ids: Optional[str] = Query(
            None, description="Comma-separated list of recipe IDs to skip without returning them"
        ),
        min_score: Optional[float] = Query(
            0.0,
            description="Minimum normalized score (0-5). 4.0 keeps the top 20% of every source",
            ge=0.0, le=5.0
        ),
        min_votes: Optional[int] = Query(0, description="Minimum number of votes", ge=0),
        max_votes: Optional[int] = Query(None, description="Maximum number of votes", ge=0),
        has_image: Optional[bool] = Query(True, description="Only recipes with images"),
        tag_ids: Optional[str] = Query(None, description="Comma-separated list of tag IDs"),
        exclude_tag_ids: Optional[str] = Query(
            None, description="Comma-separated list of tag IDs no recipe may carry"
        ),
        difficulty: Optional[str] = Query(None, description="Comma-separated difficulty levels (1,2,3)"),
        sources: Optional[str] = Query(None, description="Comma-separated list of sources"),
) -> Dict[str, Any]:
    """
    Get random recipe recommendations (8 by default) with customizable filters.
    Locked recipes will be kept in their positions and new random recipes will fill remaining slots.

    Recipes are drawn evenly from the sources in play rather than in proportion to how
    many recipes each source contributes.

    :param db: Database connection
    :param locked_ids: Comma-separated string of recipe IDs to keep locked in place
    :param count: Number of recommendations to return, locked ones included (default 8)
    :param exclude_ids: Comma-separated recipe IDs that must not be drawn, e.g. ones the
        client is already showing or holding for its next page
    :param min_score: Minimum normalized score, 0-5 (default: 0.0, no restriction)
    :param min_votes: Minimum number of votes (default: 0, no restriction)
    :param max_votes: Maximum number of votes
    :param has_image: Only include recipes with images (default: True)
    :param tag_ids: Comma-separated list of tag IDs to filter by
    :param exclude_tag_ids: Comma-separated list of tag IDs no recipe may carry
    :param difficulty: Comma-separated difficulty levels (1,2,3)
    :param sources: Comma-separated list of sources to draw from (default: all sources)
    :returns: Dictionary containing filtered recommended recipes
    """
    try:
        locked_recipe_ids = []
        if locked_ids:
            locked_recipe_ids = [id.strip() for id in locked_ids.split(",") if id.strip()]
        
        locked_recipes = []
        
        # Get locked recipes if any
        if locked_recipe_ids:
            try:
                # Convert to ObjectIds for query
                object_ids = [ObjectId(id) for id in locked_recipe_ids if ObjectId.is_valid(id)]
                locked_recipes = await db[collection].find({
                    "_id": {"$in": object_ids}
                }).to_list(len(object_ids))
            except Exception as e:
                print(f"Error fetching locked recipes: {e}")
                locked_recipes = []
        
        # Calculate how many new recipes we need
        needed_count = max(0, count - len(locked_recipes))

        new_recipes = []
        if needed_count > 0:
            skipped_ids = [ObjectId(id) for id in locked_recipe_ids if ObjectId.is_valid(id)]
            skipped_ids += [
                object_id for object_id in parse_object_ids(exclude_ids)
                if object_id not in skipped_ids
            ]
            filter_query = build_recommendation_filter(
                skipped_ids, min_score, min_votes, max_votes, has_image, tag_ids, difficulty,
                exclude_tag_ids
            )

            source_list = None
            if sources:
                source_list = [source.strip() for source in sources.split(",") if source.strip()]

            new_recipes = await sample_recipes(db, filter_query, needed_count, source_list)

        # Combine locked and new recipes
        all_recommendations = locked_recipes + new_recipes

        return {
            "recommendations": serialize_recipes(all_recommendations)
        }

    except Exception as e:
        print(f"Aggregation failed, using fallback: {str(e)}")

        # Fallback - get first 8 recipes with images
        try:
            recommendations = await db[collection].find({
                "previewImageUrlTemplate": {"$exists": True, "$nin": ["", None]}
            }).limit(8).to_list(8)

            return {
                "recommendations": serialize_recipes(recommendations)
            }
        except:
            return {"recommendations": []}


@router.get("/sources", status_code=status.HTTP_200_OK)
async def get_recipe_sources(db: AsyncIOMotorClient = Depends(get_db)) -> Dict[str, Any]:
    """
    List the sites recipes have been collected from.

    Declared before the ``/{recipe_id}`` route so the path is not read as an id.

    :param db: Database connection
    :returns: Dictionary containing the sources, alphabetically
    """
    return {"sources": sorted(await get_sources(db))}


@router.get("/", status_code=status.HTTP_200_OK)
async def get_recipes(
        db: AsyncIOMotorClient = Depends(get_db),
        page: int = Query(1, ge=1, description="Page number"),
        page_size: int = Query(20, le=100, description="Number of items per page"),
        tags: List[str] = Query(
            default=[],
            description="List of tag IDs to filter recipes. Pass multiple times for multiple tags.",
            examples=["?tags=507f1f77bcf86cd799439011&tags=507f1f77bcf86cd799439012"]
        ),
        search: Optional[str] = Query(
            None,
            description="Search text to filter recipes by title"
        ),
) -> Dict[str, Any]:
    """
    Retrieve paginated recipes with optional tag filtering.

    @param db: Database connection
    @param page: Page number (starting from 1)
    @param page_size: Number of items per page
    @param tags: Optional list of tag IDs to filter recipes (use multiple tag parameters for multiple tags)
    @param search: Optional text to search for
    @return: Dictionary containing recipes and pagination info
    @raise HTTPException: If invalid tag ID format is provided
    """
    skip = (page - 1) * page_size
    query: Dict[str, Any] = {}

    if tags:
        try:
            tag_ids = [ObjectId(tag.strip()) for tag in tags if tag.strip()]
            query["$or"] = [{field: {"$in": tag_ids}} for field in TAG_FIELDS]
        except bson_errors.InvalidId as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid tag ID format: {str(e)}"
            )

    if search:
        query["title"] = {"$regex": search, "$options": "i"}

    # Large groups of recipes share one score exactly - tens of thousands of them carry
    # the same star average and vote count - so the score alone leaves their order
    # undefined and paging through such a group would repeat and skip recipes. The id
    # breaks those ties into a stable total order.
    sort_order = [(SCORE_FIELD, -1), ("_id", -1)]
    recipes = await db[collection].find(query).skip(skip).limit(page_size).sort(sort_order).to_list(page_size)
    total = await db[collection].count_documents(query)

    return {
        "recipes": serialize_recipes(recipes),
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": (page * page_size) < total,
        "has_previous": page > 1,
    }


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_recipe(
        recipe: Recipe,
        db: AsyncIOMotorClient = Depends(get_db)
) -> str:
    """
    Creates a new recipe with converted ObjectIds.

    @param recipe: Recipe model to create
    @param db: Database connection
    @return: Created recipe ID
    @raise HTTPException: If recipe creation fails
    """
    try:
        converted_dict = prepare_recipe_document(recipe)
        result = await db[collection].insert_one(converted_dict)
        clear_sources_cache()

        if result.inserted_id:
            return str(result.inserted_id)

        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Rezept-Erstellung fehlgeschlagen"
        )

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/{recipe_id}", status_code=status.HTTP_200_OK)
async def get_recipe(recipe_id: str, db: AsyncIOMotorClient = Depends(get_db)):
    """
    Get a single recipe by ID.

    :param recipe_id: Recipe ID
    :param db: Database connection
    :returns: Serialized recipe data
    :raises HTTPException: If recipe not found
    """
    recipe = await db[collection].find_one({"_id": ObjectId(recipe_id)})
    if not recipe:
        raise HTTPException(status_code=404, detail="Rezept nicht gefunden")

    return serialize_recipe(recipe)


@router.put("/{recipe_id}", status_code=status.HTTP_204_NO_CONTENT)
async def update_recipe(recipe: Recipe, recipe_id: str, db: AsyncIOMotorClient = Depends(get_db)):
    result = await db[collection].find_one_and_update(
        {"_id": ObjectId(recipe_id)},
        {"$set": prepare_recipe_document(recipe)}
    )
    clear_sources_cache()
    if not result:
        raise HTTPException(status_code=404, detail="Rezept nicht gefunden")
    return recipe


@router.delete("/{recipe_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_recipe(recipe_id: str, db: AsyncIOMotorClient = Depends(get_db)):
    result = await db[collection].find_one_and_delete({"_id": ObjectId(recipe_id)})
    clear_sources_cache()
    if not result:
        raise HTTPException(status_code=404, detail="Rezept nicht gefunden")
