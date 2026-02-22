import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

type Tenant = { id: number; name: string; address: string; whatsapp: string };

export default function TenantsList() {
  const [items, setItems] = useState<Tenant[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch("/api/tenants")
      .then(r => r.json())
      .then(d => setItems(d.items ?? []))
      .finally(() => setLoading(false));
  }, []);

  // delete a tenant (calls your Flask API)
  async function del(id: number) {
    if (!confirm("Delete this tenant and all their statements?")) return;
    try {
      const res = await fetch(`/api/tenants/${id}`, { method: "DELETE" });
      if (!res.ok && res.status !== 204) {
        throw new Error("Failed to delete tenant");
      }
      setItems((items) => items.filter((t) => t.id !== id));
    } catch (e) {
      alert("Could not delete tenant. Check the server logs.");
    }
  }

  if (loading) return <div>Loading…</div>;

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Tenants</h1>
        {/* tip: if you moved to a React-only form, change href to /new */}
        <Link
          to="/new"
          className="px-4 py-2 rounded-full border border-yellow-600 hover:bg-yellow-600/10"
        >
          + New Tenant
        </Link>
      </div>

      <div className="overflow-hidden rounded-2xl border border-zinc-800">
        <table className="w-full text-sm">
          <thead className="bg-zinc-900">
            <tr>
              <th className="text-left p-3">Name</th>
              <th className="text-left p-3">Address</th>
              <th className="text-right p-3 w-56">Actions</th>
            </tr>
          </thead>
          <tbody>
            {items.map((t) => (
              <tr key={t.id} className="border-t border-zinc-800">
                <td className="p-3">{t.name}</td>
                <td className="p-3">{t.address}</td>
                <td className="p-3 text-right">
                  <Link
                    to={`/tenant/${t.id}`}
                    className="px-3 py-1 rounded-full border border-yellow-600"
                  >
                    Manage
                  </Link>

                  {/* Delete button */}
                  <button
                    onClick={() => del(t.id)}
                    className="ml-2 px-3 py-1 rounded-full border border-red-500"
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
            {!items.length && (
              <tr>
                <td className="p-3" colSpan={3}>
                  No tenants yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
