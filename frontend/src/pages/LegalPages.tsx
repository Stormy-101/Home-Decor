import { useEffect, useRef, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import pages from '../legal.json'

const email = 'devbystormy@gmail.com'
const website = 'https://verdantdecor.co.ke'

function LegalArticle({ page, children }: { page: keyof typeof pages, children: ReactNode }) {
  const heading = useRef<HTMLHeadingElement>(null)
  const { title, description } = pages[page]
  useEffect(() => {
    const meta = document.querySelector<HTMLMetaElement>('meta[name="description"]')
    const previous = document.title
    const summary = meta?.content
    document.title = title + ' | Verdant Decor'
    if (meta) meta.content = description
    heading.current?.focus({ preventScroll: true })
    window.scrollTo(0, 0)
    return () => {
      document.title = previous
      if (meta && summary !== undefined) meta.content = summary
    }
  }, [title, description])

  return <article className="mx-auto max-w-3xl px-5 pt-12 sm:px-8 sm:pt-20">
    <header className="mb-8 border-b border-[#d9d5cb] pb-8">
      <p className="text-[10px] uppercase tracking-[.2em]">Verdant Decor / Kenya</p>
      <h1 ref={heading} tabIndex={-1} className="font-display mt-4 text-4xl leading-tight sm:text-5xl">{title}</h1>
    </header>
    <div className="space-y-4 text-base leading-7 text-[#46463d] [&_h2]:font-display [&_h2]:mt-10 [&_h2]:text-2xl [&_h2]:text-[#272720] [&_ul]:list-disc [&_ul]:space-y-2 [&_ul]:pl-5 [&_a]:underline [&_a]:underline-offset-4 [&_a]:focus-visible:outline-2">
      {children}
      <section className="border-t border-[#d9d5cb] [overflow-wrap:anywhere]">
        <h2>Privacy contact</h2>
        <p className="mt-4">Ohes Tech Hub, trading as Verdant Decor in Kenya<br/>
          <a href={'mailto:' + email}>{email}</a><br/><a href={website}>{website}</a>
        </p>
        <p className="mt-4">{page === 'privacy-policy'
          ? <Link to="/data-deletion/">How to request data deletion</Link>
          : <Link to="/privacy-policy/">Read our Privacy Policy</Link>}</p>
      </section>
    </div>
  </article>
}

export function PrivacyPolicy() {
  return <LegalArticle page="privacy-policy">
    <p>Ohes Tech Hub trades as Verdant Decor and is the data controller for this Kenyan online store. This policy explains how we handle your personal information under the Kenya Data Protection Act, 2019 and applicable regulations, including the Data Protection (General) Regulations, 2021.</p>
    <h2>Information we collect</h2>
    <ul>
      <li>When you shop or create an account, we collect details you provide such as your name, email address, phone number and account credentials.</li>
      <li>For orders and delivery, we record the items, quantities, prices, order reference, recipient, delivery address, directions and fulfilment status.</li>
      <li>When you ask for help, we receive the messages and order details you share with our support team or shopping assistant.</li>
      <li>Technical information may include your IP address, browser type, session identifiers and pages visited.</li>
    </ul>
    <h2>Payments</h2>
    <p>Paystack processes online payments. For M-Pesa, your mobile number and transaction details are used to initiate and confirm payment. For Cash on Delivery, we record the amount due and whether payment was collected. We use payment references, amounts and status to match payments to orders and resolve refunds or disputes.</p>
    <p>Enter your PIN or card security code only in the payment provider’s secure prompt. Never send these details to us by email or chat.</p>
    <h2>Cookies and Google Analytics</h2>
    <p>We use browser storage to recognise guest carts, keep you signed in and carry order and contact details through checkout. You can clear stored data or block cookies in your browser. Doing so may sign you out or interrupt checkout.</p>
    <p>If we enable Google Analytics, Google may use cookies and device identifiers to measure visits, referral sources and how people use the store. We will seek consent where required. You can also use the <a href="https://tools.google.com/dlpage/gaoptout">Google Analytics opt-out add-on</a>.</p>
    <h2>How we use your information</h2>
    <p>We use your details to provide the services you request, process orders, arrange delivery, send updates and handle returns. We meet legal obligations such as tax reporting and pursue legitimate interests such as preventing fraud and improving the store where your rights do not override those interests. Where we rely on consent, you can withdraw it at any time.</p>
    <h2>Who receives your information</h2>
    <p>We share the details needed for each task with payment providers, delivery partners, hosting providers and customer support services. For example, a courier needs the recipient’s phone number and address. We may disclose records to authorities when legally required or to establish or defend legal claims.</p>
    <h2>Planned Facebook Login</h2>
    <p>Facebook Login is planned and is currently unavailable. We do not receive information through Facebook Login. Before introducing it, we will explain what information we would request from Meta and how we would use it.</p>
    <h2>Security and international transfers</h2>
    <p>We use safeguards such as account authentication to protect personal information. No online system can guarantee complete security. Keep your password private and contact us if you suspect unauthorised access.</p>
    <p>Some providers may process data outside Kenya. For overseas transfers we require a lawful basis under Kenyan law, such as appropriate safeguards or an adequate level of protection, and obtain consent where required.</p>
    <h2>How long we keep information</h2>
    <p>We keep information only as long as needed for the purpose collected. For example, we may need invoices after delivery for tax and accounting obligations, or payment records until a dispute is resolved. When those needs end, we delete or anonymise the data.</p>
    <h2>Your rights in Kenya</h2>
    <p>You have the right to know how we use your data and to access it. Subject to the conditions in Kenyan law, you may also:</p>
    <ul>
      <li>Ask us to correct inaccurate or misleading information or erase eligible data.</li>
      <li>Object to processing, including direct marketing, or request a restriction on use.</li>
      <li>Request a portable copy of your data or a transfer to another provider.</li>
    </ul>
    <p>Email us using the contact below to exercise your rights. We may need to verify your identity. You can also lodge a complaint with Kenya’s <a href="https://www.odpc.go.ke/">Office of the Data Protection Commissioner</a>.</p>
    <h2>Children’s privacy</h2>
    <p>Our store is intended for adults. If you believe a child under 18 has shared personal information without a parent’s or guardian’s consent, please contact us so we can investigate and remove it where appropriate.</p>
    <h2>Policy updates</h2>
    <p>We will publish changes on this page and provide additional notice of significant changes where required.</p>
  </LegalArticle>
}

export function DataDeletion() {
  return <LegalArticle page="data-deletion">
    <p>You can ask us to delete personal information linked to your account or a guest purchase. Our team reviews each request manually. You do not need to sign in or create an account.</p>
    <h2>1. Email your request</h2>
    <p>Write to <a href={'mailto:' + email + '?subject=Data%20deletion%20request'}>{email}</a> with the subject “Data deletion request”. If possible, use the email address you used when shopping. Include:</p>
    <ul>
      <li>Your name and the email address or phone number used for the account or order.</li>
      <li>Your order reference, if available, or the approximate date of purchase.</li>
      <li>What you want deleted, such as a saved address, your account or information about a guest order.</li>
    </ul>
    <p>Never include passwords, M-Pesa PINs, one-time codes or full card details.</p>
    <h2>2. Verify your identity</h2>
    <p>We compare your request with our records. We may contact you through the email address or phone number on file or ask you to confirm limited order details. If you no longer have access to those contact details, tell us so we can discuss another way to verify your identity.</p>
    <h2>3. Review and deletion</h2>
    <p>Once verified, we locate the relevant records and check which information we can erase. We respond to erasure requests within 14 days of receipt under Kenya’s Data Protection (General) Regulations, 2021. Sending an email does not automatically delete your data.</p>
    <p>We delete eligible information and explain the outcome, including any information we cannot delete and why. If we cannot verify your identity, we will explain what else we need before acting.</p>
    <h2>Records we may need to keep</h2>
    <p>We may need to retain invoices, transaction references or delivery records to meet tax and accounting obligations or resolve legal claims. We limit use to those purposes and delete or anonymise the information when retention is no longer necessary.</p>
    <h2>Information shared with providers</h2>
    <p>Where required, we notify recipients of the erasure and instruct providers processing data on our behalf to delete eligible copies. Independent providers, including payment services such as Paystack and M-Pesa, may have their own legal duties to keep transaction records. You can contact them directly about records they control.</p>
  </LegalArticle>
}
