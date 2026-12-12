import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Settings, ShieldCheck } from "lucide-react";

import { Badge, Button, Card, ErrorBanner, Input } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";

export function AdminSettingsPage() {
  const { user, setUser } = useAuthStore();
  const qc = useQueryClient();
  const [fullName, setFullName] = useState(user?.full_name || "");
  const [newPassword, setNewPassword] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const isAdmin = user?.role === "admin";

  const { data: stats } = useQuery({
    queryKey: ["admin-stats"],
    queryFn: () => apiFetch<any>("/admin/stats"),
    enabled: isAdmin,
  });

  const { data: users = [] } = useQuery({
    queryKey: ["admin-users"],
    queryFn: () => apiFetch<any[]>("/admin/users"),
    enabled: isAdmin,
  });

  const { data: settings = [] } = useQuery({
    queryKey: ["admin-settings"],
    queryFn: () => apiFetch<any[]>("/admin/settings"),
    enabled: isAdmin,
  });

  const [settingDraft, setSettingDraft] = useState<Record<string, string>>({});

  const updateProfile = useMutation({
    mutationFn: () =>
      apiFetch<any>("/auth/me", {
        method: "PUT",
        body: JSON.stringify({
          full_name: fullName,
          password: newPassword || undefined,
        }),
      }),
    onSuccess: (updated) => {
      setUser(updated);
      setNewPassword("");
      setMsg("Profile updated.");
      setError(null);
    },
    onError: (e: any) => setError(e.message),
  });

  const toggleUserActive = useMutation({
    mutationFn: ({ id, is_active }: { id: number; is_active: boolean }) =>
      apiFetch(`/admin/users/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-users"] }),
  });

  const saveSettings = useMutation({
    mutationFn: () =>
      apiFetch("/admin/settings", {
        method: "PUT",
        body: JSON.stringify(
          settings.map((s) => ({
            key: s.key,
            value: settingDraft[s.key] ?? s.value,
            is_secret: s.is_secret,
          }))
        ),
      }),
    onSuccess: () => {
      setMsg("System settings saved.");
      qc.invalidateQueries({ queryKey: ["admin-settings"] });
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-ink">Settings & Admin Panel</h1>
        <p className="text-xs text-muted mt-1">
          Manage your profile, local Ollama configuration, GSC OAuth credentials, and workspace users
        </p>
      </div>

      {error && <ErrorBanner message={error} />}
      {msg && (
        <div className="px-4 py-2.5 rounded-xl bg-success/10 border border-success/30 text-success text-xs font-medium">
          {msg}
        </div>
      )}

      <Card className="p-5 max-w-xl space-y-4">
        <div className="flex items-center gap-2">
          <Settings className="w-4 h-4 text-indigo" />
          <h2 className="font-display font-bold text-sm text-ink">Your Account Profile</h2>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-semibold mb-1">Full Name</label>
            <Input value={fullName} onChange={(e) => setFullName(e.target.value)} />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">New Password (optional)</label>
            <Input
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="Leave blank to keep current"
            />
          </div>
        </div>
        <Button size="sm" onClick={() => updateProfile.mutate()} disabled={updateProfile.isPending}>
          Save Profile
        </Button>
      </Card>

      {isAdmin && (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
            {[
              { label: "Users", val: stats?.total_users ?? 0 },
              { label: "Projects", val: stats?.total_projects ?? 0 },
              { label: "Crawl Jobs", val: stats?.total_crawls ?? 0 },
              { label: "Pages Crawled", val: stats?.total_pages_crawled ?? 0 },
              { label: "Active Crawls", val: stats?.active_crawls ?? 0 },
            ].map((item) => (
              <Card key={item.label} className="p-4">
                <p className="text-[11px] text-muted">{item.label}</p>
                <p className="font-display font-bold text-xl text-ink tabular-nums mt-1">{item.val}</p>
              </Card>
            ))}
          </div>

          <Card className="p-5 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-indigo" />
                <h2 className="font-display font-bold text-sm text-ink">Integration & System Settings</h2>
              </div>
              <Button size="sm" onClick={() => saveSettings.mutate()}>
                Save Settings
              </Button>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {settings.map((s) => (
                <div key={s.key}>
                  <label className="block font-mono text-[11px] font-semibold text-muted mb-1">
                    {s.key}
                  </label>
                  <Input
                    type={s.is_secret ? "password" : "text"}
                    value={settingDraft[s.key] ?? s.value}
                    onChange={(e) =>
                      setSettingDraft((prev) => ({ ...prev, [s.key]: e.target.value }))
                    }
                  />
                </div>
              ))}
            </div>
          </Card>

          <Card className="overflow-hidden">
            <div className="px-5 py-3.5 border-b border-border">
              <h2 className="font-display font-bold text-sm text-ink">User Management</h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-border bg-surface-muted/60 text-muted">
                    <th className="py-2.5 px-4">Name</th>
                    <th className="py-2.5 px-4">Email</th>
                    <th className="py-2.5 px-4">Role</th>
                    <th className="py-2.5 px-4">Status</th>
                    <th className="py-2.5 px-4 text-right">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {users.map((u) => (
                    <tr key={u.id} className="border-b border-border/60 last:border-0">
                      <td className="py-2.5 px-4 font-semibold">{u.full_name}</td>
                      <td className="py-2.5 px-4 font-mono">{u.email}</td>
                      <td className="py-2.5 px-4">
                        <Badge variant={u.role === "admin" ? "indigo" : "neutral"}>{u.role}</Badge>
                      </td>
                      <td className="py-2.5 px-4">
                        <Badge variant={u.is_active ? "success" : "error"}>
                          {u.is_active ? "Active" : "Disabled"}
                        </Badge>
                      </td>
                      <td className="py-2.5 px-4 text-right">
                        {u.id !== user?.id && (
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() =>
                              toggleUserActive.mutate({ id: u.id, is_active: !u.is_active })
                            }
                          >
                            {u.is_active ? "Deactivate" : "Activate"}
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
