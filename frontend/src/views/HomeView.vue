<script setup lang="ts">
import { onMounted, computed, ref } from 'vue'
import { useRecipeStore } from '@/stores/recipeStore'
import { useTagStore } from '@/stores/tagStore'
import { useCategoryStore } from '@/stores/categoryStore'
import { storeToRefs } from 'pinia'
import { useRouter } from 'vue-router'
import { formatNumber } from '@/utils/numberFormatter'
import { tagImageUrl } from '@/utils/tagImage'

const recipeStore = useRecipeStore()
const tagStore = useTagStore()
const categoryStore = useCategoryStore()
const { tags, loading: tagsLoading } = storeToRefs(tagStore)
const { categories, loading: categoriesLoading } = storeToRefs(categoryStore)
const router = useRouter()

// Group tags by category
const groupedTags = computed(() => {
  if (!tags.value || !categories.value) return []

  // Create category groups with their tags
  const categoryGroups = categories.value
    .map((category) => {
      const categoryTags = tags.value.filter((tag) => tag.categoryId === category.id)
      return {
        category,
        tags: categoryTags
      }
    })
    .filter((group) => group.tags.length > 0) // Only show categories that have tags

  // Add uncategorized tags group
  const uncategorizedTags = tags.value.filter((tag) => !tag.categoryId || tag.categoryId === null)
  if (uncategorizedTags.length > 0) {
    categoryGroups.push({
      category: {
        id: 'uncategorized',
        name: 'Weitere Tags',
        description: 'Tags ohne Kategorie',
        createdAt: '',
        updatedAt: ''
      },
      tags: uncategorizedTags
    })
  }

  return categoryGroups
})

const loading = computed(() => tagsLoading.value || categoriesLoading.value)

onMounted(async () => {
  await Promise.all([tagStore.fetchTags(), categoryStore.fetchCategories()])
})

const handleTagClick = (tagId: string) => {
  recipeStore.setTagFilter([tagId])
  router.push('/recipes')
}

// Tags whose image file turned out to be missing. Only part of the tag vocabulary was
// given an illustration, and a tag added since has none at all, so the card falls back
// to a plain tinted panel rather than leaving a broken image icon. A shared placeholder
// image would be worse: the only one in the assets weighs more than every tag image put
// together, for a thumbnail 96px tall.
const tagsWithoutImage = ref<Set<string>>(new Set())

const tagImage = (tag: { id: string; name: string }): string | null =>
  tagsWithoutImage.value.has(tag.id) ? null : tagImageUrl(tag.name)

const handleImageError = (tagId: string) => {
  tagsWithoutImage.value = new Set(tagsWithoutImage.value).add(tagId)
}
</script>

<template>
  <main>
    <section class="categories-section">
      <div v-if="loading" class="text-center mt-4">
        <p class="text-dark dark:text-light">Lade Kategorien...</p>
      </div>

      <div v-else>
        <div v-for="group in groupedTags" :key="group.category.id" class="category-group mb-8">
          <div class="category-header mb-4">
            <h2 class="text-2xl font-bold text-dark dark:text-light mb-2">
              {{ group.category.name }}
            </h2>
            <p class="text-gray-600 dark:text-gray-300 text-sm">
              {{ group.category.description }}
            </p>
          </div>

          <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-4">
            <div
              v-for="tag in group.tags"
              :key="tag.id"
              class="tag-item group cursor-pointer bg-light dark:bg-secondary p-4 transition-all duration-200 hover:bg-gold-light dark:hover:bg-gold"
              @click="handleTagClick(tag.id)"
            >
              <img
                v-if="tagImage(tag)"
                :src="tagImage(tag)!"
                :alt="tag.name"
                loading="lazy"
                class="w-full h-24 object-cover mb-2"
                @error="handleImageError(tag.id)"
              />
              <div v-else class="w-full h-24 mb-2 bg-secondary-light dark:bg-primary"></div>
              <p
                class="text-center text-sm font-medium text-dark dark:text-light group-hover:text-primary"
              >
                {{ tag.name }}
              </p>
              <p
                class="text-center text-xs text-gray-500 dark:text-gray-400 group-hover:text-primary mt-1"
              >
                {{ formatNumber(tag.usage_count) }} Rezepte
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  </main>
</template>

<style scoped>
.categories-section {
  margin-top: 2rem;
  padding: 0 1rem;
}

.category-group {
  border-bottom: 1px solid #e5e7eb;
}

.category-group:last-child {
  border-bottom: none;
}

.dark .category-group {
  border-bottom-color: #374151;
}

.category-header h2 {
  font-weight: 700;
  letter-spacing: -0.025em;
}

.tag-item {
  border-radius: 0;
  border: 1px solid #e5e7eb;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
}

.dark .tag-item {
  border-color: #374151;
}

.tag-item img {
  transition: transform 0.3s ease;
  border-radius: 0;
}

.tag-item:hover img {
  transform: scale(1.05);
}

.tag-item:hover {
  box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
  transform: translateY(-1px);
}

@media (min-width: 768px) {
  .categories-section {
    padding: 0 2rem;
  }
}

@media (min-width: 1024px) {
  .categories-section {
    padding: 0 3rem;
  }
}
</style>
