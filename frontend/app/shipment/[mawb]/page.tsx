const API_URL =
  process.env.NEXT_PUBLIC_API_URL ||
  "http://localhost:8000";

type Props = {
  params: {
    mawb: string;
  };
};

async function getShipment(mawb: string) {
  const res = await fetch(
    `${API_URL}/shipments/mawb/${mawb}`,
    {
      cache: "no-store",
    }
  );

  if (!res.ok) {
    return null;
  }

  return res.json();
}

export default async function ShipmentPage({ params }: Props) {
  const shipment = await getShipment(params.mawb);

  if (!shipment) {
    return (
      <main className="p-8">
        <h1 className="text-3xl font-bold">
          Shipment not found
        </h1>
      </main>
    );
  }

  return (
    <main className="p-8">
      <h1 className="text-3xl font-bold mb-6">
        Shipment {shipment.mawb}
      </h1>

      <div className="space-y-2">
        <p><strong>MAWB:</strong> {shipment.mawb}</p>
        <p><strong>Invoice:</strong> {shipment.invoice_number}</p>
        <p><strong>Invoice Date:</strong> {shipment.invoice_date}</p>

        <p><strong>Shipper:</strong> {shipment.shipper}</p>
        <p><strong>Consignee:</strong> {shipment.consignee}</p>
        <p><strong>Departure Airport:</strong> {shipment.departure_airport}</p>

        <p><strong>Value:</strong> ${shipment.total_value}</p>
        <p><strong>Quantity:</strong> {shipment.total_quantity}</p>
        <p><strong>Cartons:</strong> {shipment.total_cartons}</p>

        <p><strong>Net Weight:</strong> {shipment.net_weight}</p>
        <p><strong>Gross Weight:</strong> {shipment.gross_weight}</p>

        <hr className="my-4" />

        <p>
          <strong>Customs Status:</strong>{" "}
          {shipment.customs_status}
        </p>

        <p>
          <strong>Status Source:</strong>{" "}
          {shipment.customs_status_source}
        </p>

        <p>
          <strong>Status Updated:</strong>{" "}
          {shipment.customs_status_updated_at}
        </p>
      </div>
    </main>
  );
}