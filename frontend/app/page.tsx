"use client";

import { useEffect, useState } from "react";

const API_URL =
  process.env.NEXT_PUBLIC_API_URL ||
  "http://localhost:8000"

type Shipment = {
  id: string;
  mawb: string;
  invoice_number: string;
  consignee: string;
  total_value: string;
  total_cartons: string;
  total_quantity: string;
  customs_status: string;
  delivery_status: string;
  delivery_status_time: string;
};

export default function Home() {
  const [shipments, setShipments] = useState<Shipment[]>([]);
  const [loading, setLoading] = useState(false);

  async function loadShipments() {
    const res = await fetch(`${API_URL}/shipments`);
    const data = await res.json();
    setShipments(data);
  }

  async function refreshFromGmail() {
    try {
      setLoading(true);

      await fetch(`${API_URL}/check-gmail-all`, {
        method: "POST",
      });

      await fetch(`${API_URL}/check-gmail-departures`, {
        method: "POST",
      });

      await fetch(`${API_URL}/check-gmail-customs`, {
        method: "POST",
      });

      await loadShipments();
    } catch (error) {
      console.error(error);
      alert("Failed to refresh Gmail data");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadShipments();
  }, []);

  function formatDateTime(value: string) {
    if (!value) return "";
    return new Date(value).toLocaleString();
  }

  function renderCustomsStatus(status: string) {
    switch (status) {
      case "Held":
        return "🔴 Held";
      case "Released":
        return "🟢 Released";
      case "Passed":
        return "🟢 Passed";
      case "Pending":
        return "🟡 Pending";
      default:
        return "⚪ Unknown";
    }
  }

  function renderDeliveryStatus(status: string) {
    switch (status) {
      case "Departed":
        return "✈️ Departed";
      case "Delivered":
        return "📦 Delivered";
      case "Pending":
        return "🟡 Pending";
      default:
        return "⚪ Unknown";
    }
  }

  return (
    <main className="min-h-screen bg-black text-white p-8">
      <div className="flex items-center justify-between mb-8">
        <h1 className="text-4xl font-bold">
          Hillfield Shipment Dashboard
        </h1>

        <button
          onClick={refreshFromGmail}
          disabled={loading}
          className="rounded bg-blue-600 px-4 py-2 font-semibold text-white hover:bg-blue-500 disabled:bg-gray-600"
        >
          {loading
            ? "Refreshing..."
            : "Check Gmail & Refresh Database"}
        </button>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full border border-gray-700 text-sm">
          <thead>
            <tr className="bg-gray-800 text-white">
              <th className="border border-gray-700 p-2 text-left">
                MAWB
              </th>
              <th className="border border-gray-700 p-2 text-left">
                Invoice
              </th>
              <th className="border border-gray-700 p-2 text-left">
                Consignee
              </th>
              <th className="border border-gray-700 p-2 text-left">
                Value
              </th>
              <th className="border border-gray-700 p-2 text-left">
                Cartons
              </th>
              <th className="border border-gray-700 p-2 text-left">
                Quantity
              </th>
              <th className="border border-gray-700 p-2 text-left">
                Customs
              </th>
              <th className="border border-gray-700 p-2 text-left">
                Shipment Status
              </th>
              <th className="border border-gray-700 p-2 text-left">
                Status Time
              </th>
            </tr>
          </thead>

          <tbody>
            {shipments.map((shipment) => (
              <tr
                key={shipment.id}
                className={`hover:bg-gray-900 ${
                  shipment.customs_status === "Held"
                    ? "bg-red-950"
                    : shipment.delivery_status === "Departed"
                    ? "bg-green-950"
                    : ""
                }`}
              >
                <td className="border border-gray-700 p-2">
                  <a
                    href={`/shipment/${shipment.mawb}`}
                    className="text-blue-400 underline hover:text-blue-300"
                  >
                    {shipment.mawb}
                  </a>
                </td>

                <td className="border border-gray-700 p-2">
                  {shipment.invoice_number}
                </td>

                <td className="border border-gray-700 p-2">
                  {shipment.consignee}
                </td>

                <td className="border border-gray-700 p-2">
                  ${shipment.total_value}
                </td>

                <td className="border border-gray-700 p-2">
                  {shipment.total_cartons}
                </td>

                <td className="border border-gray-700 p-2">
                  {shipment.total_quantity}
                </td>

                <td className="border border-gray-700 p-2 font-semibold">
                  {renderCustomsStatus(shipment.customs_status)}
                </td>

                <td className="border border-gray-700 p-2 font-semibold">
                  {renderDeliveryStatus(shipment.delivery_status)}
                </td>

                <td className="border border-gray-700 p-2">
                  {formatDateTime(shipment.delivery_status_time)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </main>
  );
}