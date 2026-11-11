export type NavItem = {
  to: string;
  /** Translation key of the menu label. */
  label: string;
};

export const navItems: NavItem[] = [{ to: "/", label: "nav.dashboard" }];
