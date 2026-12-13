"use client";
import Section from "@/components/Section";
import { useAuth } from "@/lib/auth";

export default function Layout({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const tabs = [
    { href: "/settings", label: "Account" }, { href: "/settings/appearance", label: "Appearance" }, { href: "/settings/camera", label: "Camera" },
    { href: "/settings/notifications", label: "Notifications" }, { href: "/settings/privacy", label: "Privacy and data" },
    ...(user?.role === "admin" ? [{ href: "/settings/users", label: "Users" }] : []),
  ];
  return <Section title="Settings" desc="Your account, how the dashboard looks, and how the camera and notifications are set up." tabs={tabs}>{children}</Section>;
}
