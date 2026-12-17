import type { Product } from '../types/product'

export type ApiProduct = { id: number; name: string; description: string; price: string; category: number; category_name: string; is_featured: boolean; images: {image: string}[]; variants: NonNullable<Product['variants']> }

export const mapProduct = (item: ApiProduct): Product => ({
  id: item.id, name: item.name, description: item.description,
  category: item.category_name, categoryId: item.category, price: Number(item.price), image: item.images[0]?.image ?? '',
  tag: item.is_featured ? 'Featured' : undefined, variants: item.variants,
})
