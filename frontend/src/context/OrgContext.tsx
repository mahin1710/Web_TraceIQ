import React, { createContext, useCallback, useContext, useEffect, useState } from "react";

import { Organization, orgApi } from "@/api/organizations";
import { useAuth } from "@/context/AuthContext";

const ACTIVE_ORG_KEY = "traceiq_active_org_id";

interface OrgContextValue {
  organizations: Organization[];
  activeOrg: Organization | null;
  isLoading: boolean;
  setActiveOrgId: (id: string) => void;
  refreshOrgs: () => Promise<void>;
}

const OrgContext = createContext<OrgContextValue | undefined>(undefined);

export function OrgProvider({ children }: { children: React.ReactNode }) {
  const { isAuthenticated } = useAuth();
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [activeOrgId, setActiveOrgIdState] = useState<string | null>(() =>
    localStorage.getItem(ACTIVE_ORG_KEY)
  );
  const [isLoading, setIsLoading] = useState(false);

  const setActiveOrgId = useCallback((id: string) => {
    localStorage.setItem(ACTIVE_ORG_KEY, id);
    setActiveOrgIdState(id);
  }, []);

  const refreshOrgs = useCallback(async () => {
    if (!isAuthenticated) {
      setOrganizations([]);
      return;
    }
    setIsLoading(true);
    try {
      const list = await orgApi.listOrgs();
      setOrganizations(list);
      if (list.length > 0) {
        const stored = localStorage.getItem(ACTIVE_ORG_KEY);
        const stillValid = list.some((o) => o.id === stored);
        if (!stillValid) {
          setActiveOrgId(list[0].id);
        }
      } else {
        localStorage.removeItem(ACTIVE_ORG_KEY);
        setActiveOrgIdState(null);
      }
    } finally {
      setIsLoading(false);
    }
  }, [isAuthenticated, setActiveOrgId]);

  useEffect(() => {
    refreshOrgs();
  }, [refreshOrgs]);

  const activeOrg =
    organizations.find((o) => o.id === activeOrgId) || organizations[0] || null;

  return (
    <OrgContext.Provider
      value={{
        organizations,
        activeOrg,
        isLoading,
        setActiveOrgId,
        refreshOrgs,
      }}
    >
      {children}
    </OrgContext.Provider>
  );
}

export function useOrg(): OrgContextValue {
  const ctx = useContext(OrgContext);
  if (!ctx) {
    throw new Error("useOrg must be used within an OrgProvider");
  }
  return ctx;
}
