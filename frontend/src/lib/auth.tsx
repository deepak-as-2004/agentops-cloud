"use client";

import React, { createContext, useContext, useEffect, useState, useCallback } from "react";
import { auth as authApi, type User, type Org } from "@/lib/api";

interface AuthState {
  user: User | null;
  orgs: Org[];
  currentOrg: Org | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, fullName: string) => Promise<void>;
  logout: () => Promise<void>;
  setCurrentOrg: (org: Org) => void;
  refresh: () => Promise<void>;
}

const AuthContext = createContext<AuthState | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [orgs, setOrgs] = useState<Org[]>([]);
  const [currentOrg, setCurrentOrg] = useState<Org | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const data = await authApi.me();
      setUser(data.user);
      setOrgs(data.organizations);
      setCurrentOrg((prev) => {
        if (prev && data.organizations.some((o) => o.id === prev.id)) {
          return prev;
        }
        return data.organizations[0] ?? null;
      });
    } catch {
      setUser(null);
      setOrgs([]);
      setCurrentOrg(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    let isSubscribed = true;
    authApi
      .me()
      .then((data) => {
        if (!isSubscribed) return;
        setUser(data.user);
        setOrgs(data.organizations);
        setCurrentOrg((prev) => {
          if (prev && data.organizations.some((o) => o.id === prev.id)) {
            return prev;
          }
          return data.organizations[0] ?? null;
        });
      })
      .catch(() => {
        if (!isSubscribed) return;
        setUser(null);
        setOrgs([]);
        setCurrentOrg(null);
      })
      .finally(() => {
        if (isSubscribed) {
          setIsLoading(false);
        }
      });

    return () => {
      isSubscribed = false;
    };
  }, []);

  const login = async (email: string, password: string) => {
    await authApi.login({ email, password });
    await refresh();
  };

  const register = async (email: string, password: string, fullName: string) => {
    await authApi.register({ email, password, full_name: fullName });
    await refresh();
  };

  const logout = async () => {
    await authApi.logout();
    setUser(null);
    setOrgs([]);
    setCurrentOrg(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        orgs,
        currentOrg,
        isLoading,
        isAuthenticated: !!user,
        login,
        register,
        logout,
        setCurrentOrg: (org: Org) => setCurrentOrg(org),
        refresh,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
