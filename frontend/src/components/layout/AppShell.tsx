import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  Bell,
  Building2,
  FileText,
  FolderKanban,
  Gauge,
  LayoutDashboard,
  LogOut,
  MailPlus,
  Moon,
  Server,
  Settings,
  Shield,
  Sun,
  UserCircle,
  Users,
  Workflow,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/AuthContext";
import { useOrg } from "@/context/OrgContext";
import { cn } from "@/lib/utils";

const telemetryItems = [
  { to: "/", label: "Overview", icon: LayoutDashboard },
  { to: "/projects", label: "Projects", icon: FolderKanban },
  { to: "/errors", label: "Errors", icon: AlertTriangle },
  { to: "/performance", label: "Performance", icon: Gauge },
  { to: "/traces", label: "Traces", icon: Workflow },
  { to: "/servers", label: "Servers", icon: Server },
  { to: "/logs", label: "Logs", icon: FileText },
  { to: "/alerts", label: "Alerts", icon: Bell },
];

const orgItems = [
  { to: "/org/overview", label: "Organization", icon: Building2 },
  { to: "/org/members", label: "Team Members", icon: Users },
  { to: "/org/invitations", label: "Invitations", icon: MailPlus },
  { to: "/org/roles", label: "Role Management", icon: Shield },
  { to: "/org/settings", label: "Org Settings", icon: Settings },
  { to: "/profile", label: "My Profile", icon: UserCircle },
];

export function AppShell() {
  const [dark, setDark] = useState(false);
  const { user, logout } = useAuth();
  const { organizations, activeOrg, setActiveOrgId } = useOrg();

  const toggleTheme = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
  };

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      <aside className="hidden w-64 shrink-0 flex-col bg-slate-950 text-slate-100 md:flex">
        <div className="flex h-16 items-center gap-2.5 border-b border-slate-800 px-6">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-600 text-white">
            <Activity className="h-4 w-4" />
          </div>
          <div>
            <span className="text-base font-bold tracking-tight">TraceIQ</span>
            <p className="text-[11px] text-slate-400">Observability SaaS</p>
          </div>
        </div>

        <div className="border-b border-slate-800 p-3">
          <label htmlFor="orgSwitcher" className="mb-1 block text-[11px] font-medium uppercase tracking-wider text-slate-400">
            Active Organization
          </label>
          <select
            id="orgSwitcher"
            className="w-full rounded-md border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
            value={activeOrg?.id || ""}
            onChange={(e) => {
              if (e.target.value) setActiveOrgId(e.target.value);
            }}
          >
            {organizations.length === 0 ? (
              <option value="">No organizations</option>
            ) : (
              organizations.map((org) => (
                <option key={org.id} value={org.id}>
                  {org.name} ({org.my_role})
                </option>
              ))
            )}
          </select>
        </div>

        <nav className="flex-1 space-y-4 overflow-y-auto p-3">
          <div className="space-y-1">
            <p className="px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Monitoring
            </p>
            {telemetryItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/"}
                  className={({ isActive }) =>
                    cn(
                      "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                      isActive
                        ? "bg-slate-800 text-white"
                        : "text-slate-400 hover:bg-slate-900 hover:text-slate-100"
                    )
                  }
                >
                  <Icon className="h-4 w-4" />
                  {item.label}
                </NavLink>
              );
            })}
          </div>

          <div className="space-y-1">
            <p className="px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Team &amp; Workspace
            </p>
            {orgItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className={({ isActive }) =>
                    cn(
                      "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                      isActive
                        ? "bg-slate-800 text-white"
                        : "text-slate-400 hover:bg-slate-900 hover:text-slate-100"
                    )
                  }
                >
                  <Icon className="h-4 w-4" />
                  {item.label}
                </NavLink>
              );
            })}
          </div>
        </nav>

        <div className="border-t border-slate-800 p-4 space-y-1">
          <div className="truncate text-xs font-medium text-slate-200">{user?.full_name}</div>
          <div className="truncate text-[11px] text-slate-400">{user?.email}</div>
        </div>
      </aside>

      <div className="flex flex-1 flex-col">
        <header className="flex h-16 items-center justify-between border-b bg-card px-6">
          <div className="flex items-center gap-2 md:hidden">
            <Activity className="h-5 w-5 text-primary" />
            <span className="font-bold">TraceIQ</span>
          </div>
          <div className="hidden items-center gap-2 text-sm font-medium text-muted-foreground md:flex">
            <span>{activeOrg ? activeOrg.name : "No Active Organization"}</span>
            {activeOrg && (
              <Badge variant="outline" className="uppercase">
                {activeOrg.my_role}
              </Badge>
            )}
            {user && !user.is_verified && <Badge variant="warning">Email Unverified</Badge>}
          </div>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={toggleTheme}
              aria-label="Toggle dark mode"
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
              <span>{dark ? "Light" : "Dark"}</span>
            </Button>
            <Button variant="ghost" size="sm" onClick={() => logout()}>
              <LogOut className="h-4 w-4" />
              <span>Sign out</span>
            </Button>
          </div>
        </header>

        <main className="flex-1 p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
