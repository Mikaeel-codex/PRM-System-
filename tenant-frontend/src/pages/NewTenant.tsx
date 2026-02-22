import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";

export default function NewTenant() {
  const nav = useNavigate();
  const [form, setForm] = useState({ name: "", address: "", whatsapp: "" });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  function onChange(e: React.ChangeEvent<HTMLInputElement>) {
    setForm({ ...form, [e.target.name]: e.target.value });
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true); setError("");
    try {
      const res = await fetch("/api/tenants", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(form),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.error || "Failed to create tenant");
      }
      const created = await res.json();
      // go to React tenant page
      nav(`/tenant/${created.id}`);
    } catch (err: any) {
      setError(err.message || "Something went wrong");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="max-w-xl">
      <div className="flex items-center justify-between mb-4">
        <h1 className="text-2xl font-semibold">New Tenant</h1>
        <Link to="/" className="px-3 py-1 rounded-full border border-zinc-700">← Back</Link>
      </div>

      {error && <div className="mb-3 text-red-400 text-sm">{error}</div>}

      <form onSubmit={onSubmit} className="space-y-4">
        <label className="block">
          <span className="text-sm opacity-80">Name</span>
          <input
            className="mt-1 w-full bg-zinc-900 border border-zinc-700 rounded px-3 py-2"
            name="name" value={form.name} onChange={onChange} required
          />
        </label>
        <label className="block">
          <span className="text-sm opacity-80">Address</span>
          <input
            className="mt-1 w-full bg-zinc-900 border border-zinc-700 rounded px-3 py-2"
            name="address" value={form.address} onChange={onChange} required
          />
        </label>
        <label className="block">
          <span className="text-sm opacity-80">WhatsApp (e.g. 0821234567)</span>
          <input
            className="mt-1 w-full bg-zinc-900 border border-zinc-700 rounded px-3 py-2"
            name="whatsapp" value={form.whatsapp} onChange={onChange} required
          />
        </label>

        <div className="flex gap-2">
          <button
            type="submit"
            disabled={saving}
            className="px-4 py-2 rounded-full border border-yellow-600 disabled:opacity-60"
          >
            {saving ? "Saving…" : "Save Tenant"}
          </button>
          <Link to="/" className="px-4 py-2 rounded-full border border-zinc-700">Cancel</Link>
        </div>
      </form>
    </div>
  );
}
