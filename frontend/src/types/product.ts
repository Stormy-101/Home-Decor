export type ProductVariant = { id: number; colour: string; sku: string; stock_quantity: number; is_available: boolean }
export type Product = { id: number; name: string; category: string; categoryId?: number; price: number; image: string; tag?: string; description?: string; variants?: ProductVariant[] }
