import { useEffect, useState } from "react";
import { useParams, Link, useNavigate } from "react-router-dom";

type Tenant = { id: number; name: string; address: string; whatsapp: string };
type Statement = {
  id: number;
  due_date: string | null;
  total: number;
  paid: boolean;
  paid_amount: number | null;
  paid_date: string | null;
};

export default function TenantPage() {
  const { id } = useParams();
  const nav = useNavigate();

  const [tenant, setTenant] = useState<Tenant | null>(null);
  const [unpaid, setUnpaid] = useState<Statement[]>([]);
  const [loading, setLoading] = useState(true);

  // helpers
  const fdate = (iso?: string | null) =>
    iso ? new Date(iso).toLocaleDateString() : "—";
  const money = (n: number | null | undefined) =>
    "R" + (Number(n ?? 0)).toFixed(2);

  useEffect(() => {
    if (!id) return;
    (async () => {
      setLoading(true);
      try {
        const [tRes, uRes] = await Promise.all([
          fetch(`/api/tenants/${id}`),
          fetch(`/api/tenants/${id}/statements?paid=false`)
        ]);
        const t = await tRes.json();
        const u = await uRes.json();
        setTenant(t);
        setUnpaid(u.items ?? []);
        // optional breadcrumb name
        if (t?.name) sessionStorage.setItem("currentTenantName", t.name);
      } finally {
        setLoading(false);
      }
    })();
  }, [id]);

  async function delStatement(sid: number) {
    if (!confirm("Delete this statement?")) return;
    await fetch(`/api/statements/${sid}`, { method: "DELETE" });
    setUnpaid(x => x.filter(s => s.id !== sid));
  }

  if (loading) return <div>Loading…</div>;
  if (!tenant) return <div>Tenant not found.</div>;

  return (
    <div className="max-w-5xl">
      {/* Header: name + contact */}
      <h1 className="text-3xl font-semibold mb-2">{tenant.name}</h1>
      <p className="text-sm leading-6 mb-4">
        <b className="opacity-80">Address:</b> {tenant.address}<br />
        <b className="opacity-80">WhatsApp:</b> {tenant.whatsapp}
      </p>

      {/* Top actions */}
      <div className="flex gap-3 flex-wrap mb-6">
        <Link
          to={`/tenant/${tenant.id}/statement/new`}
          className="px-3 py-1 rounded-full border border-yellow-600"
        >
          + Create Monthly Rent Statement
        </Link>
        <Link
          to={`/tenant/${tenant.id}#history`}
          className="px-3 py-1 rounded-full border border-zinc-700"
        >
          History
        </Link>
        <Link
          to={`/tenant/${tenant.id}/edit`}
          className="px-3 py-1 rounded-full border border-zinc-700"
          onClick={(e) => {
            e.preventDefault();
            alert("Edit Details page not implemented yet. (Add a React form at /tenant/:id/edit)");
          }}
        >
          Edit Details
        </Link>
        <Link to="/" className="px-3 py-1 rounded-full border border-zinc-700">
          ← Back
        </Link>
      </div>

      {/* Table title */}
      <h2 className="text-xl font-semibold mb-3">Rent Tracking / History</h2>

      {/* Unpaid table */}
      <div className="overflow-hidden rounded-2xl border border-zinc-800">
        <table className="w-full text-sm">
          <thead className="bg-zinc-900">
            <tr>
              <th className="text-left p-3">Due date</th>
              <th className="text-left p-3">Status</th>
              <th className="text-left p-3">Total</th>
              <th className="text-left p-3 w-[340px]">Actions</th>
            </tr>
          </thead>
          <tbody>
            {unpaid.map((s) => (
              <tr key={s.id} className="border-t border-zinc-800">
                <td className="p-3">{fdate(s.due_date)}</td>
                <td className="p-3">
                  <span className="px-2 py-0.5 rounded-full border border-yellow-600 text-xs">
                    UNPAID
                  </span>
                </td>
                <td className="p-3">{money(s.total)}</td>
                <td className="p-3">
                  <div className="flex gap-2 flex-wrap">
                    <a
                      href={`/statements/${s.id}`}
                      className="px-3 py-1 rounded-full border border-zinc-700"
                    >
                      Open
                    </a>
                    <a
                      href={`/statements/${s.id}/edit`}
                      className="px-3 py-1 rounded-full border border-zinc-700"
                    >
                      Edit Statement
                    </a>
                    <a
                      href={`/statements/${s.id}#pay`}
                      className="px-3 py-1 rounded-full border border-zinc-700"
                    >
                      Mark Paid
                    </a>
                    <button
                      onClick={() => delStatement(s.id)}
                      className="px-3 py-1 rounded-full border border-red-500"
                    >
                      Delete
                    </button>
                  </div>
                </td>
              </tr>
            ))}

            {!unpaid.length && (
              <tr className="border-t border-zinc-800">
                <td className="p-3" colSpan={4}>
                  No unpaid statements. See{" "}
                  <Link to={`/tenant/${tenant.id}#history`} className="underline">
                    History
                  </Link>{" "}
                  for paid ones.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* optional anchor for future paid-history section */}
      <div id="history" />
    </div>
  );
}
