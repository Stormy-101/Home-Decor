import { Route, Routes } from 'react-router-dom'
import SiteLayout from './layouts/SiteLayout'
import { CataloguePage, HomePage } from './pages/HomePage'
import { LoginPage, ProductPage, RegisterPage, SellerPage } from './pages/Pages'
import ProductDashboard from './pages/ProductDashboard'
import { CartPage, CheckoutPage, CustomerAccountPage, TrackOrderPage } from './pages/CustomerPages'
import MpesaPaymentPage from './pages/MpesaPaymentPage'
import PaystackReturnPage from './pages/PaystackReturnPage'

import { PrivacyPolicy, DataDeletion } from './pages/LegalPages'

export default function App() {
  return <Routes><Route element={<SiteLayout/>}><Route path="/" element={<HomePage/>}/><Route path="/catalogue" element={<CataloguePage/>}/><Route path="/products/:id" element={<ProductPage/>}/><Route path="/cart" element={<CartPage/>}/><Route path="/checkout" element={<CheckoutPage/>}/><Route path="/payments/:orderId" element={<MpesaPaymentPage/>}/><Route path="/payments/paystack/return" element={<PaystackReturnPage/>}/><Route path="/track" element={<TrackOrderPage/>}/><Route path="/account" element={<CustomerAccountPage/>}/><Route path="/login" element={<LoginPage/>}/><Route path="/register" element={<RegisterPage/>}/><Route path="/seller" element={<SellerPage/>}/><Route path="/admin/products" element={<ProductDashboard/>}/><Route path="/privacy-policy/" element={<PrivacyPolicy/>}/><Route path="/data-deletion/" element={<DataDeletion/>}/><Route path="*" element={<HomePage/>}/></Route></Routes>
}
