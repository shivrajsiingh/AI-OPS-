import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { NavSection, Organization, Project, User } from "@/types";

interface AppState {
  token: string | null;
  user: User | null;
  organizations: Organization[];
  activeOrgId: string | null;
  projects: Project[];
  activeProjectId: string | null;
  environmentFilter: string;
  activeSection: NavSection;
  globalSearch: string;

  setAuth: (token: string, user: User, orgs: Organization[]) => void;
  setOrganizations: (orgs: Organization[]) => void;
  setActiveOrgId: (orgId: string) => void;
  setProjects: (projects: Project[]) => void;
  setActiveProjectId: (projectId: string) => void;
  setEnvironmentFilter: (env: string) => void;
  setActiveSection: (section: NavSection) => void;
  setGlobalSearch: (q: string) => void;
  logout: () => void;
}

export const useAppStore = create<AppState>()(
  persist(
    (set) => ({
      token: null,
      user: null,
      organizations: [],
      activeOrgId: null,
      projects: [],
      activeProjectId: null,
      environmentFilter: "all",
      activeSection: "command-center",
      globalSearch: "",

      setAuth: (token, user, orgs) =>
        set({
          token,
          user,
          organizations: orgs,
          activeOrgId: orgs[0]?.id ?? null,
          projects: [],
          activeProjectId: null,
          activeSection: "command-center",
        }),
      setOrganizations: (organizations) => set({ organizations }),
      setActiveOrgId: (activeOrgId) =>
        set({ activeOrgId, activeProjectId: null, projects: [] }),
      setProjects: (projects) =>
        set((state) => ({
          projects,
          activeProjectId:
            projects.find((p) => p.id === state.activeProjectId)?.id ??
            projects[0]?.id ??
            null,
        })),
      setActiveProjectId: (activeProjectId) => set({ activeProjectId }),
      setEnvironmentFilter: (environmentFilter) => set({ environmentFilter }),
      setActiveSection: (activeSection) => set({ activeSection }),
      setGlobalSearch: (globalSearch) => set({ globalSearch }),
      logout: () =>
        set({
          token: null,
          user: null,
          organizations: [],
          activeOrgId: null,
          projects: [],
          activeProjectId: null,
          activeSection: "command-center",
        }),
    }),
    { name: "ai-ops-session" }
  )
);
