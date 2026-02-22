// src/App.tsx
import { BrowserRouter, Routes, Route, Link, useLocation } from "react-router-dom";
import Dashboard from "./pages/Dashboard";
import TenantPage from "./pages/TenantPage";
import NewTenant from "./pages/NewTenant";

function Header() {
  const { pathname } = useLocation();
  const onDashboard = pathname === "/";
  const onNew = pathname === "/new";
  const onTenant = pathname.startsWith("/tenant/");

  return (
    <header className="border-b border-zinc-800 p-4">
      <div className="max-w-5xl mx-auto flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Link to="/" className="font-semibold">Dashboard</Link>
          {onNew && <span className="opacity-60">/ New Tenant</span>}
          {onTenant && <span className="opacity-60">/ Tenant</span>}
        </div>
        <nav className="flex gap-3 text-sm">
          {onDashboard && (
            <Link to="/new" className="px-3 py-1 rounded-full border border-yellow-600">
              + New Tenant
            </Link>
          )}
          <span className="opacity-70">React + Tailwind</span>
        </nav>
      </div>
    </header>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen bg-zinc-950 text-zinc-100">
        <Header />
        <main className="max-w-5xl mx-auto p-4">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/new" element={<NewTenant />} />
            <Route path="/tenant/:id" element={<TenantPage />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}
