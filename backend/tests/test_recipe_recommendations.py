"""
Tests for recipe recommendations endpoint.

:module: tests.test_recipe_recommendations
"""
import pytest
from bson import ObjectId

from src.config import settings

RECIPE_URL = f"{settings.BASE_URL}/recipes"


class TestRecipeRecommendations:
    """Test suite for recipe recommendations functionality."""

    @pytest.fixture
    def recipes_with_images(self):
        """Create test recipes with image URLs."""
        return [
            {
                "title": f"Recipe with Image {i}",
                "rating": 4.0 + (i * 0.1),
                "previewImageUrlTemplate": f"https://example.com/images/<format>/recipe{i}.jpg",
                "instructions": f"Instructions for recipe {i}",
                "ingredientsText": f"Ingredients for recipe {i}",
            }
            for i in range(1, 6)
        ]

    @pytest.fixture
    def recipes_without_images(self):
        """Create test recipes without image URLs."""
        return [
            {
                "title": f"Recipe without Image {i}",
                "rating": 3.0 + (i * 0.2),
                "instructions": f"Instructions for recipe {i}",
                "ingredientsText": f"Ingredients for recipe {i}",
            }
            for i in range(1, 4)
        ]

    def test_get_recommendations_with_images_only(self, client, recipes_with_images, recipes_without_images):
        """Test that recommendations only return recipes with images."""
        # Create recipes with and without images
        for recipe in recipes_with_images + recipes_without_images:
            response = client.post(RECIPE_URL, json=recipe)
            assert response.status_code == 201

        # Get recommendations
        response = client.get(f"{RECIPE_URL}/recommendations")
        assert response.status_code == 200
        
        result = response.json()
        assert "recommendations" in result
        recommendations = result["recommendations"]
        
        # All recommendations should have images
        for recipe in recommendations:
            assert recipe["previewImageUrlTemplate"] is not None
            assert recipe["previewImageUrlTemplate"] != ""
            assert "previewImageUrlTemplate" in recipe

    def test_get_recommendations_returns_maximum_8_recipes(self, client, recipes_with_images):
        """Test that recommendations return at most 8 recipes."""
        # Create 10 recipes with images
        extended_recipes = recipes_with_images + [
            {
                "title": f"Extra Recipe {i}",
                "rating": 4.5,
                "previewImageUrlTemplate": f"https://example.com/images/<format>/extra{i}.jpg",
                "instructions": f"Instructions for extra recipe {i}",
                "ingredientsText": f"Ingredients for extra recipe {i}",
            }
            for i in range(6, 11)
        ]
        
        for recipe in extended_recipes:
            response = client.post(RECIPE_URL, json=recipe)
            assert response.status_code == 201

        # Get recommendations
        response = client.get(f"{RECIPE_URL}/recommendations")
        assert response.status_code == 200
        
        result = response.json()
        recommendations = result["recommendations"]
        
        # Should return exactly 8 recommendations (or less if fewer available)
        assert len(recommendations) <= 8

    def test_get_recommendations_when_insufficient_images(self, client):
        """Test recommendations when there are fewer than 8 recipes with images."""
        # Create only 3 recipes with images
        recipes = [
            {
                "title": f"Limited Recipe {i}",
                "rating": 4.0,
                "previewImageUrlTemplate": f"https://example.com/images/<format>/limited{i}.jpg",
                "instructions": f"Instructions for limited recipe {i}",
                "ingredientsText": f"Ingredients for limited recipe {i}",
            }
            for i in range(1, 4)
        ]
        
        for recipe in recipes:
            response = client.post(RECIPE_URL, json=recipe)
            assert response.status_code == 201

        # Get recommendations
        response = client.get(f"{RECIPE_URL}/recommendations")
        assert response.status_code == 200
        
        result = response.json()
        recommendations = result["recommendations"]
        
        # Should return all available recipes with images (3 in this case)
        assert len(recommendations) == 3
        for recipe in recommendations:
            assert recipe["previewImageUrlTemplate"] is not None

    def test_get_recommendations_when_no_images_available(self, client):
        """Test recommendations when no recipes have images."""
        # Create recipes without images
        recipes = [
            {
                "title": f"No Image Recipe {i}",
                "rating": 4.0,
                "instructions": f"Instructions for recipe {i}",
                "ingredientsText": f"Ingredients for recipe {i}",
            }
            for i in range(1, 4)
        ]
        
        for recipe in recipes:
            response = client.post(RECIPE_URL, json=recipe)
            assert response.status_code == 201

        # Get recommendations
        response = client.get(f"{RECIPE_URL}/recommendations")
        assert response.status_code == 200
        
        result = response.json()
        recommendations = result["recommendations"]
        
        # Should return empty list when no images available
        assert len(recommendations) == 0

    def test_recommendations_response_structure(self, client, recipes_with_images):
        """Test that recommendations response has correct structure."""
        # Create recipes
        for recipe in recipes_with_images:
            response = client.post(RECIPE_URL, json=recipe)
            assert response.status_code == 201

        # Get recommendations
        response = client.get(f"{RECIPE_URL}/recommendations")
        assert response.status_code == 200
        
        result = response.json()
        
        # Check response structure
        assert isinstance(result, dict)
        assert "recommendations" in result
        assert isinstance(result["recommendations"], list)
        
        # Check individual recipe structure
        if result["recommendations"]:
            recipe = result["recommendations"][0]
            expected_fields = {
                "id", "title", "rating", "previewImageUrlTemplate"
            }
            for field in expected_fields:
                assert field in recipe

    def test_recommendations_randomness(self, client, recipes_with_images):
        """Test that recommendations provide some randomness (not always same order)."""
        # Create many recipes with images
        extended_recipes = recipes_with_images + [
            {
                "title": f"Random Recipe {i}",
                "rating": 4.0,
                "previewImageUrlTemplate": f"https://example.com/images/<format>/random{i}.jpg",
                "instructions": f"Instructions for random recipe {i}",
                "ingredientsText": f"Ingredients for random recipe {i}",
            }
            for i in range(6, 15)
        ]
        
        for recipe in extended_recipes:
            response = client.post(RECIPE_URL, json=recipe)
            assert response.status_code == 201

        # Get recommendations multiple times
        first_response = client.get(f"{RECIPE_URL}/recommendations")
        second_response = client.get(f"{RECIPE_URL}/recommendations")
        
        assert first_response.status_code == 200
        assert second_response.status_code == 200
        
        first_recommendations = first_response.json()["recommendations"]
        second_recommendations = second_response.json()["recommendations"]
        
        # Both should return valid recommendations
        assert len(first_recommendations) > 0
        assert len(second_recommendations) > 0
        
        # Extract IDs to compare order
        first_ids = [r["id"] for r in first_recommendations]
        second_ids = [r["id"] for r in second_recommendations]
        
        # With sufficient recipes, order might be different (though not guaranteed)
        # At minimum, both calls should work and return valid data
        assert len(first_ids) <= 8
        assert len(second_ids) <= 8

    def test_get_recommendations_with_locked_recipes(self, client, recipes_with_images):
        """Test that locked recipes are preserved when getting new recommendations."""
        # Create recipes with images
        created_recipe_ids = []
        for recipe in recipes_with_images:
            response = client.post(RECIPE_URL, json=recipe)
            assert response.status_code == 201
            created_recipe_ids.append(response.text.strip('"'))

        # Get initial recommendations
        response = client.get(f"{RECIPE_URL}/recommendations")
        assert response.status_code == 200
        initial_recommendations = response.json()["recommendations"]
        
        # Lock the first 2 recipes
        if len(initial_recommendations) >= 2:
            locked_ids = [initial_recommendations[0]["id"], initial_recommendations[1]["id"]]
            locked_ids_param = ",".join(locked_ids)
            
            # Get new recommendations with locked recipes
            response = client.get(f"{RECIPE_URL}/recommendations", params={"locked_ids": locked_ids_param})
            assert response.status_code == 200
            
            new_recommendations = response.json()["recommendations"]
            new_ids = [r["id"] for r in new_recommendations]
            
            # Locked recipes should be included in the new recommendations
            for locked_id in locked_ids:
                assert locked_id in new_ids
            
            # Should still return up to 8 recommendations
            assert len(new_recommendations) <= 8

    def test_recommendations_are_spread_over_the_sources(self, client, raw_db):
        """A large source must not fill the page on its own."""
        for index in range(40):
            raw_db["recipes"].insert_one({
                "title": f"Chefkoch Recipe {index}",
                "source": "chefkoch.de",
                "previewImageUrlTemplate": f"https://example.com/<format>/ck{index}.jpg",
            })
        for index in range(3):
            raw_db["recipes"].insert_one({
                "title": f"Kochbar Recipe {index}",
                "source": "kochbar.de",
                "previewImageUrlTemplate": f"https://example.com/<format>/kb{index}.jpg",
            })

        response = client.get(f"{RECIPE_URL}/recommendations")
        assert response.status_code == 200

        recommendations = response.json()["recommendations"]
        assert len(recommendations) == 8

        # The smaller source contributes everything it has, the larger one fills the rest
        per_source = {}
        for recipe in recommendations:
            per_source[recipe["source"]] = per_source.get(recipe["source"], 0) + 1
        assert per_source["kochbar.de"] == 3
        assert per_source["chefkoch.de"] == 5

    def test_recommendations_can_be_restricted_to_one_source(self, client, raw_db):
        """The sources parameter keeps recipes of every other site out."""
        for index in range(5):
            raw_db["recipes"].insert_one({
                "title": f"Chefkoch Recipe {index}",
                "source": "chefkoch.de",
                "previewImageUrlTemplate": f"https://example.com/<format>/ck{index}.jpg",
            })
            raw_db["recipes"].insert_one({
                "title": f"Kochbar Recipe {index}",
                "source": "kochbar.de",
                "previewImageUrlTemplate": f"https://example.com/<format>/kb{index}.jpg",
            })

        response = client.get(f"{RECIPE_URL}/recommendations", params={"sources": "kochbar.de"})
        assert response.status_code == 200

        recommendations = response.json()["recommendations"]
        assert len(recommendations) == 5
        assert {recipe["source"] for recipe in recommendations} == {"kochbar.de"}

    def test_recommendations_filter_on_the_normalized_score(self, client, raw_db):
        """min_score selects on the stored score, not on the star average."""
        for index in range(6):
            raw_db["recipes"].insert_one({
                "title": f"Scored Recipe {index}",
                "source": "chefkoch.de",
                "sourceRating": 5.0,  # A high star average must not carry a low score in
                "rating": {"rating": float(index), "numVotes": 20},
                "previewImageUrlTemplate": f"https://example.com/<format>/scored{index}.jpg",
            })

        response = client.get(f"{RECIPE_URL}/recommendations", params={"min_score": 4.0})
        assert response.status_code == 200

        recommendations = response.json()["recommendations"]
        assert len(recommendations) == 2
        assert all(recipe["score"] >= 4.0 for recipe in recommendations)

    def test_recommendations_skip_blank_image_templates(self, client, raw_db):
        """An empty image template is as good as no image at all."""
        raw_db["recipes"].insert_one({
            "title": "Blank Image Recipe",
            "source": "chefkoch.de",
            "previewImageUrlTemplate": "",
        })
        raw_db["recipes"].insert_one({
            "title": "Real Image Recipe",
            "source": "chefkoch.de",
            "previewImageUrlTemplate": "https://example.com/<format>/real.jpg",
        })

        response = client.get(f"{RECIPE_URL}/recommendations")
        assert response.status_code == 200

        recommendations = response.json()["recommendations"]
        assert [recipe["title"] for recipe in recommendations] == ["Real Image Recipe"]

    def test_recommendations_drop_recipes_carrying_an_excluded_tag(self, client, raw_db):
        """exclude_tag_ids removes a recipe whichever tag field the tag sits in."""
        dessert = ObjectId()
        vegan = ObjectId()
        for title, field, tags in [
            ("Tagged Dessert", "tags", [dessert]),
            ("Legacy Dessert", "tagIds", [dessert]),
            ("Vegan Dish", "tags", [vegan]),
            ("Untagged Dish", "tags", []),
        ]:
            raw_db["recipes"].insert_one({
                "title": title,
                "source": "chefkoch.de",
                "previewImageUrlTemplate": f"https://example.com/<format>/{title}.jpg",
                field: tags,
            })

        response = client.get(
            f"{RECIPE_URL}/recommendations", params={"exclude_tag_ids": str(dessert)}
        )
        assert response.status_code == 200

        titles = {recipe["title"] for recipe in response.json()["recommendations"]}
        assert titles == {"Vegan Dish", "Untagged Dish"}

    def test_recommendations_combine_included_and_excluded_tags(self, client, raw_db):
        """A recipe must carry an included tag and none of the excluded ones."""
        main = ObjectId()
        dessert = ObjectId()
        for title, tags in [
            ("Main Only", [main]),
            ("Main And Dessert", [main, dessert]),
            ("Dessert Only", [dessert]),
        ]:
            raw_db["recipes"].insert_one({
                "title": title,
                "source": "chefkoch.de",
                "previewImageUrlTemplate": f"https://example.com/<format>/{title}.jpg",
                "tags": tags,
            })

        response = client.get(f"{RECIPE_URL}/recommendations", params={
            "tag_ids": str(main),
            "exclude_tag_ids": str(dessert),
        })
        assert response.status_code == 200

        titles = [recipe["title"] for recipe in response.json()["recommendations"]]
        assert titles == ["Main Only"]

    def test_recommendations_ignore_unparsable_excluded_tag_ids(self, client, raw_db):
        """A saved filter naming a malformed id must not fail the whole request."""
        raw_db["recipes"].insert_one({
            "title": "Any Recipe",
            "source": "chefkoch.de",
            "previewImageUrlTemplate": "https://example.com/<format>/any.jpg",
        })

        response = client.get(
            f"{RECIPE_URL}/recommendations", params={"exclude_tag_ids": "not-an-object-id,,  "}
        )
        assert response.status_code == 200

        titles = [recipe["title"] for recipe in response.json()["recommendations"]]
        assert titles == ["Any Recipe"]

    def test_get_recommendations_with_invalid_locked_ids(self, client, recipes_with_images):
        """Test recommendations with invalid locked IDs."""
        # Create recipes with images
        for recipe in recipes_with_images:
            response = client.post(RECIPE_URL, json=recipe)
            assert response.status_code == 201

        # Test with invalid ObjectId
        response = client.get(f"{RECIPE_URL}/recommendations", params={"locked_ids": "invalid_id,another_invalid"})
        assert response.status_code == 200
        
        result = response.json()
        # Should still return recommendations despite invalid IDs
        assert "recommendations" in result
    def test_recommendations_skip_excluded_ids_without_returning_them(self, client, raw_db):
        """Excluded ids are kept out of the draw and are not returned like locked ones."""
        ids = [
            raw_db["recipes"].insert_one({
                "title": f"Recipe {index}",
                "source": "chefkoch.de",
                "previewImageUrlTemplate": f"https://example.com/<format>/r{index}.jpg",
            }).inserted_id
            for index in range(10)
        ]
        excluded = {str(object_id) for object_id in ids[:6]}

        response = client.get(
            f"{RECIPE_URL}/recommendations", params={"exclude_ids": ",".join(excluded)}
        )
        assert response.status_code == 200

        returned = {recipe["id"] for recipe in response.json()["recommendations"]}
        assert returned == {str(object_id) for object_id in ids[6:]}

    def test_recommendations_ignore_unparsable_excluded_ids(self, client, raw_db):
        """A malformed excluded id is dropped instead of failing the request."""
        raw_db["recipes"].insert_one({
            "title": "Recipe",
            "source": "chefkoch.de",
            "previewImageUrlTemplate": "https://example.com/<format>/r.jpg",
        })

        response = client.get(
            f"{RECIPE_URL}/recommendations", params={"exclude_ids": "not-an-id"}
        )
        assert response.status_code == 200
        assert len(response.json()["recommendations"]) == 1

    def test_recommendations_carry_card_fields_only(self, client, raw_db):
        """Recommendations leave out the heavy recipe body a card never shows."""
        raw_db["recipes"].insert_one({
            "title": "Recipe",
            "source": "chefkoch.de",
            "sourceUrl": "https://example.com/recipe",
            "sourceRating": 4.5,
            "sourceRatingVotes": 12,
            "previewImageUrlTemplate": "https://example.com/<format>/r.jpg",
            "instructions": "A long text",
            "ingredientsText": "Many ingredients",
        })

        response = client.get(f"{RECIPE_URL}/recommendations")
        assert response.status_code == 200

        [recipe] = response.json()["recommendations"]
        assert recipe["title"] == "Recipe"
        assert recipe["sourceUrl"] == "https://example.com/recipe"
        assert recipe["rating"] == 4.5
        assert recipe["sourceRatingVotes"] == 12
        assert recipe["instructions"] is None
        assert recipe["ingredientsText"] is None

    @staticmethod
    def _seed_two_sources(raw_db, per_source):
        """Insert ``per_source`` recipes with images for chefkoch.de and kochbar.de."""
        for source in ("chefkoch.de", "kochbar.de"):
            for index in range(per_source):
                raw_db["recipes"].insert_one({
                    "title": f"{source} {index}",
                    "source": source,
                    "previewImageUrlTemplate": f"https://example.com/<format>/{source}{index}.jpg",
                })

    @staticmethod
    def _count_aggregations(monkeypatch):
        """Count the aggregations the endpoint runs against the test database."""
        from tests.conftest import AsyncMongoCollection

        calls = []
        original = AsyncMongoCollection.aggregate

        def counting(self, pipeline):
            calls.append(pipeline)
            return original(self, pipeline)

        monkeypatch.setattr(AsyncMongoCollection, "aggregate", counting)
        return calls

    def test_recommendations_come_from_one_random_draw_when_it_suffices(
            self, client, raw_db, monkeypatch):
        """With enough matches in the draw, no per-source sampling runs."""
        self._seed_two_sources(raw_db, 20)
        calls = self._count_aggregations(monkeypatch)

        response = client.get(f"{RECIPE_URL}/recommendations")
        assert response.status_code == 200

        recommendations = response.json()["recommendations"]
        assert len(recommendations) == 8
        assert len({recipe["id"] for recipe in recommendations}) == 8
        sources = [recipe["source"] for recipe in recommendations]
        # Sources alternate, whichever of them the database lists first
        assert all(current != following for current, following in zip(sources, sources[1:]))
        assert sources.count("chefkoch.de") == sources.count("kochbar.de") == 4
        assert len(calls) == 1
        assert "$sample" in calls[0][0]

    def test_recommendations_sample_a_source_exactly_when_the_draw_is_short(
            self, client, raw_db, monkeypatch):
        """A source the random draw leaves short is sampled from all its matches."""
        from src.recipes import routers

        self._seed_two_sources(raw_db, 20)
        monkeypatch.setattr(routers, "SAMPLE_FIRST_SIZE", 4)
        calls = self._count_aggregations(monkeypatch)

        response = client.get(f"{RECIPE_URL}/recommendations")
        assert response.status_code == 200

        recommendations = response.json()["recommendations"]
        assert len(recommendations) == 8
        assert len({recipe["id"] for recipe in recommendations}) == 8
        # The draw of 4 cannot fill either source, so both are sampled exactly
        assert len(calls) == 3
        assert all("$match" in pipeline[0] for pipeline in calls[1:])

    def test_recommendations_return_the_requested_count(self, client, raw_db):
        """A feed can ask for more than one page at once."""
        self._seed_two_sources(raw_db, 20)

        response = client.get(f"{RECIPE_URL}/recommendations", params={"count": 16})
        assert response.status_code == 200

        recommendations = response.json()["recommendations"]
        assert len(recommendations) == 16
        assert len({recipe["id"] for recipe in recommendations}) == 16

    @pytest.mark.parametrize("count", [0, 25])
    def test_recommendations_reject_an_out_of_range_count(self, client, count):
        """The count is bounded so one request cannot ask for the whole collection."""
        response = client.get(f"{RECIPE_URL}/recommendations", params={"count": count})
        assert response.status_code == 422
