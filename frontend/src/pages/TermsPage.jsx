import LegalPage from "./LegalPage";

export default function TermsPage() {
  return <LegalPage title="Terms of use" updated="22 December 2026">
    <p>Njira is a voice-and-SMS service intended to help independent truck drivers discover return loads posted by shippers. Use of the service does not guarantee that a load will be available or that a shipper will accept a reservation.</p>
    <h2>Accurate listings</h2><p>Shippers must provide accurate cargo, weight, route, pickup, price and contact details and must have authority to offer the load. Listings may be removed where information is false, unsafe or unlawful.</p>
    <h2>Driver confirmation</h2><p>A load is reserved only after the driver explicitly confirms the offer and the marketplace successfully commits the reservation. Drivers and shippers should verify operational details directly before dispatch.</p>
    <h2>Communications</h2><p>By using the call flow, the driver requests operational SMS messages about a match or reservation. Shippers receive a reservation notice when their listed load is reserved. Carrier fees may apply.</p>
    <h2>Availability and liability</h2><p>The service may be unavailable or return no match. Njira does not provide freight insurance, payment escrow, route tracking, transport licences or legal advice. Users remain responsible for verifying cargo, permits, vehicle capacity, safety and contractual terms.</p>
    <h2>Operator review</h2><p>These terms are a product draft and must be reviewed and adapted by the operating entity and local counsel before being presented as binding terms.</p>
  </LegalPage>;
}
