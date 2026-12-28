// Member app shell: left sidebar on a computer; on a phone a top bar and a bottom bar
// (Home, Cases, Brief, My File, Menu). The sidebar is a navy binder. The page you are on is an index tab cut from the
// page's own paper: it runs out of the binder and joins the open page, so "where am I" needs no second colour.
// Rows are one line (the description is the tooltip); tools are grouped by what they are for, the plan is the quiet
// second fact, and a plan you don't have folds to one "Unlock" row. The menu never shows a price.
// Event day (Admin › Switches): only the event's tools are listed, in the order of the event checklist; the rest are
// closed on the server and left out of the menu.
import { Suspense, useEffect, useRef, useState } from "react";
import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Bell, BriefcaseBusiness, FileText, Gauge, Grid2x2, Home, IdCard, Images, Lock, LogOut, Menu, Shield, Target, X,
  ClipboardList, LifeBuoy, ChevronRight, Sparkles, Presentation, Shapes, Globe, Headphones, FileSearch, TrendingUp,
  CalendarCheck, Video, Library, ScrollText, Wrench, MessagesSquare, BadgeIndianRupee, Mic, Newspaper, FolderKanban,
  Megaphone, BookOpen, GraduationCap, Users, Send, Radar, PhoneCall, FileSignature, Stethoscope, Share2, Flag, PenLine, ListChecks,
} from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { captureAttribution, track } from "@/lib/attribution";
import { FEATURES, MENU_GROUPS, PLAN_RANK } from "@/lib/features";
import brand from "@/brand";
import ErrorBoundary from "./ErrorBoundary";
import Logo from "./Logo";
import { Spinner } from "./ui";

export const NAV_MAIN = [
  { to: "/app", key: "home", label: "Home", sub: "Where you are and what's next", icon: Home, end: true },
  // In the order of the event checklist (13 Dec 2026), named as on the event slides. Generate Proposal is inside Cases.
  { to: "/app/readiness", key: "readiness", label: "Readiness Score", sub: "Six skills, out of 60", icon: Gauge, feature: "readiness" },
  { to: "/app/start", key: "start", label: "Niche Snapshot", sub: "Your niche, with the EDE framework", icon: Target, feature: "start" },
  { to: "/app/cases", key: "cases", label: "Cases", sub: "Work along with Akshat, then a proposal", icon: ClipboardList, feature: "frameworks" },
  { to: "/app/linkedin", key: "linkedin", label: "LinkedIn Review", sub: "Your profile through a client's eyes", icon: IdCard, feature: "linkedin" },
  { to: "/app/decks", key: "presentation", label: "Presentation Builder", sub: "A client deck from a framework", icon: Presentation, feature: "presentation" },
  { to: "/app/visuals", key: "visuals", label: "Visual Builder", sub: "Your words as pictures", icon: Shapes, feature: "visuals" },
  { to: "/app/website", key: "website", label: "Website Builder", sub: "Your live website", icon: Globe, feature: "my_website" },
  { to: "/app/goal-map", key: "goal", label: "Goal Map", sub: "Your income goal in clients and fees", icon: Flag, feature: "start" },
  { to: "/app/linkedin-posts", key: "li_posts", label: "LinkedIn Posts", sub: "A week of posts, with images", icon: PenLine, feature: "li_posts" },
  { to: "/app/brief", key: "brief", label: "Meeting Brief", sub: "Prepare for any company", icon: BriefcaseBusiness, feature: "brief" },
  { to: "/app/plan-of-action", key: "plan_of_action", label: "Plan of Action", sub: "What you have, what comes next", icon: ListChecks, feature: "plan_of_action" },
  { to: "/app/practice", key: "practice", label: "Practice in Pictures", sub: "What you built, drawn for you", icon: Images, feature: "practice" },
  { to: "/app/file", key: "file", label: "My Consulting File", sub: "Everything you've made", icon: FileText, feature: "file" },
];
const NAV_ACCOUNT = [
  { to: "/app/inbox", key: "inbox", label: "Inbox", sub: "Messages from the team", icon: Bell },
  { to: "/app/support", key: "support", label: "Support", sub: "Ask the team", icon: LifeBuoy, feature: "support" },
  { to: "/app/tools", key: "tools", label: "All tools", sub: "What each plan opens", icon: Grid2x2 },
];
// One icon per tool, so a list of tools can be scanned by shape as well as by name.
const TOOL_ICON = {
  presentation: Presentation, visuals: Shapes, website: Globe, listen: Headphones, doc_reader: FileSearch, progress: TrendingUp,
  program: CalendarCheck, calls: Video, recordings: Library, recaps: ScrollText, action_tools: Wrench, akshat_ai: MessagesSquare,
  offer_card: BadgeIndianRupee, story_bank: Mic, insight_pack: Newspaper, portfolio: FolderKanban, pitch: Megaphone,
  research: BookOpen, mentorship_tools: GraduationCap, network_finder: Users, outreach: Send, radar: Radar,
  call_prep: PhoneCall, proposal: FileSignature, client_diagnostic: Stethoscope, social_builder: Share2, bootcamps: Flag,
};
const PLAN_NAME = { free: "Free account", member: "Member plan", l1: "L1", l2: "L2 Mentorship" };   // no prices in the menu
const navByKey = (k) => NAV_MAIN.find((i) => i.key === k);
const BAR = [
  { ...navByKey("home") },
  { ...navByKey("cases") },
  { ...navByKey("brief"), label: "Brief" },
  { ...navByKey("file"), label: "My File" },
];
const EVENT_BAR = [BAR[0], BAR[1], BAR[2], { ...navByKey("plan_of_action"), label: "Plan" }];

const iconBtn = "w-11 h-11 grid place-items-center rounded-bzbtn border border-bz-line text-bz-muted hover:text-bz-ink hover:bg-bz-raised";

function NavItem({ item, onGo, locked, badge }) {
  const { to, key, label, sub, icon: Icon, end } = item;
  return (
    <NavLink to={to} end={end} onClick={onGo} data-testid={`nav-${key}`} title={sub}
      aria-label={locked ? `${label} (not on your plan)` : undefined}
      className={({ isActive }) => `relative flex items-center gap-3 pl-3 min-h-[42px] text-[14px] transition-colors ${isActive
        ? "mr-0 pr-4 rounded-l-bzbtn bg-[var(--bz-paper)] text-[var(--bz-paper-ink)] font-bold shadow-[inset_3px_0_0_rgb(29_78_216)]"
        : `mr-3 pr-3 rounded-bzbtn hover:bg-bz-raised ${locked ? "text-bz-faint" : "text-bz-ink font-medium"}`}`}>
      {({ isActive }) => (
        <>
          <Icon className={`w-[18px] h-[18px] shrink-0 ${isActive ? "text-[rgb(29_78_216)]" : locked ? "text-bz-faint" : "text-bz-muted"}`}
            strokeWidth={1.7} aria-hidden />
          <span className="min-w-0 flex-1 truncate">{label}</span>
          {locked && !isActive && <Lock className="w-3.5 h-3.5 shrink-0 text-bz-faint" aria-hidden />}
          {badge ? <span className="min-w-[20px] h-5 px-1.5 rounded-bztag text-[11px] font-bold grid place-items-center bg-bz-gold text-bz-on-accent">{badge}</span> : null}
        </>
      )}
    </NavLink>
  );
}

function GroupLabel({ children, note }) {
  return (
    <div className="flex items-baseline justify-between gap-2 pl-3 pr-3 mr-3 pt-5 pb-1.5">
      <span className="text-[13px] font-semibold text-bz-ink">{children}</span>
      {note && <span className="text-[12px] text-bz-faint">{note}</span>}
    </div>
  );
}

// A plan's tools. Included in your plan: listed. Not included: one row that says how many tools and links to the
// plans, with "Show tools" to see their names (still marked locked).
function PlanGroup({ g, mine, onGo, locked }) {
  const included = PLAN_RANK[mine] >= PLAN_RANK[g.plan];
  const { pathname } = useLocation();
  const here = g.keys.some((k) => FEATURES[k].to && pathname.startsWith(FEATURES[k].to));
  const [show, setShow] = useState(false);
  const items = g.keys.map((k) => (
    <NavItem key={k} onGo={onGo} locked={locked({ feature: k })}
      item={{ to: FEATURES[k].to, key: k, label: FEATURES[k].name, sub: FEATURES[k].what, icon: TOOL_ICON[k] || Sparkles }} />
  ));
  if (included) return (<><GroupLabel note={PLAN_NAME[g.plan]}>{g.title}</GroupLabel>{items}</>);
  return (
    <>
      <GroupLabel note={PLAN_NAME[g.plan]}>{g.title}</GroupLabel>
      <div className="mr-3 flex items-center min-h-[42px] rounded-bzbtn hover:bg-bz-raised">
        <button type="button" onClick={() => setShow((v) => !v)} aria-expanded={show || here} data-testid={`nav-show-${g.plan}`}
          className="flex-1 min-w-0 flex items-center gap-3 pl-3 pr-2 min-h-[42px] text-[13.5px] text-bz-muted hover:text-bz-ink text-left">
          <Lock className="w-[18px] h-[18px] shrink-0 text-bz-faint" strokeWidth={1.7} aria-hidden />
          <span className="truncate">{show || here ? "Hide" : "Show"} {g.keys.length} tools</span>
          <ChevronRight className={`w-3.5 h-3.5 shrink-0 text-bz-faint transition-transform ${show || here ? "rotate-90" : ""}`} aria-hidden />
        </button>
        <Link to="/app/plans" onClick={onGo} data-testid={`nav-unlock-${g.plan}`}
          className="shrink-0 px-3 min-h-[42px] grid place-items-center text-[13.5px] font-semibold text-bz-gold hover:text-bz-gold-light">Unlock</Link>
      </div>
      {(show || here) && <div className="mt-1">{items}</div>}
    </>
  );
}

function MenuBody({ onGo, user, plan, unread, onLogout }) {
  const feat = plan?.features || {};
  const admin = user?.role === "admin";
  const locked = (i) => i.feature && !admin && !feat[i.feature];
  const mine = admin ? "l2" : plan?.plan || "free";
  const event = !!plan?.event_day;                                     // closed today: left out of the menu
  const shown = (i) => !(event && i.feature && (plan?.event_locked || []).includes(i.feature));
  const initial = (user?.name || user?.phone || "?").replace(/^\+91/, "").slice(0, 1).toUpperCase();
  const navRef = useRef(null);
  const { pathname } = useLocation();
  useEffect(() => {                      // keep the open tab in view when the list is long
    const el = navRef.current?.querySelector('[aria-current="page"]');
    if (el) el.scrollIntoView({ block: "center" });
  }, [pathname]);
  return (
    <div className="flex flex-col h-full min-h-0">
      <Link to="/app" onClick={onGo} className={`px-2 ${onGo ? "mr-16" : "mr-3"}`} aria-label={`${brand.name} home`}><Logo /></Link>
      <nav ref={navRef} aria-label="Main" className="nav-scroll mt-3 flex flex-col gap-0.5 overflow-y-auto no-scrollbar pt-1 pb-6 flex-1 min-h-0">
        <GroupLabel>{event ? "Today's tools" : "Start here"}</GroupLabel>
        {NAV_MAIN.filter(shown).map((i) => <NavItem key={i.to} item={i} onGo={onGo} locked={locked(i)} />)}
        {!event && MENU_GROUPS.map((g) => <PlanGroup key={g.plan} g={g} mine={mine} onGo={onGo} locked={locked} />)}
        <GroupLabel>Help</GroupLabel>
        {NAV_ACCOUNT.filter((i) => shown(i) && !(event && i.key === "tools")).map((i) => (
          <NavItem key={i.to} item={i} onGo={onGo} locked={locked(i)} badge={i.key === "inbox" ? unread : 0} />
        ))}
        {admin && <NavItem item={{ to: "/admin", key: "admin", label: "Admin panel", sub: "Team only", icon: Shield }} onGo={onGo} />}
      </nav>
      <div className="pt-3 mr-3 border-t border-bz-line flex items-center gap-2 px-1">
        <Link to="/app/account" onClick={onGo} data-testid="nav-account"
          className="flex items-center gap-3 min-w-0 flex-1 rounded-bzbtn hover:bg-bz-raised p-1.5">
          <span className="font-display w-9 h-9 shrink-0 rounded-full grid place-items-center text-[17px] font-[500] bg-bz-raised text-bz-ink">{initial}</span>
          <span className="min-w-0">
            <span className="block text-sm font-semibold truncate">{user?.name || user?.phone}</span>
            <span className="block text-[12px] text-bz-muted truncate" data-testid="nav-plan">
              {admin ? "Team" : PLAN_NAME[mine]}{plan?.period === "yearly" ? ", yearly" : ""}
            </span>
          </span>
        </Link>
        <button type="button" onClick={onLogout} title="Log out" aria-label="Log out" data-testid="logout"
          className="w-11 h-11 grid place-items-center rounded-bzbtn text-bz-muted hover:text-bz-ink hover:bg-bz-raised shrink-0">
          <LogOut className="w-4 h-4" strokeWidth={1.75} />
        </button>
      </div>
    </div>
  );
}

// Redirects to /login?next=… when logged out.
export function RequireAuth({ children }) {
  const { user, checking } = useAuth();
  const { pathname, search } = useLocation();
  if (checking || user === null) return <div className="min-h-screen grid place-items-center"><Spinner /></div>;
  if (!user) return <Navigate to={`/login?next=${encodeURIComponent(pathname + search)}`} replace />;
  return children;
}

export default function AppShell() {
  const { user, plan, logout } = useAuth();
  const { pathname, search } = useLocation();
  const navigate = useNavigate();
  const [drawer, setDrawer] = useState(false);

  useEffect(() => { captureAttribution(search); }, [search]);
  useEffect(() => { track("page_view", { path: pathname }); setDrawer(false); window.scrollTo(0, 0); }, [pathname]);

  const inbox = useQuery({ queryKey: ["inbox"], queryFn: async () => (await api.get("/inbox")).data, enabled: !!user, staleTime: 60_000 });
  const unread = inbox.data?.unread || 0;
  const menu = { user, plan, unread, onLogout: async () => { await logout(); navigate("/login", { replace: true }); } };

  return (
    <div className="min-h-screen flex font-bz text-bz-ink antialiased">
      <aside className="chrome no-print hidden lg:flex flex-col w-[272px] shrink-0 pl-3 pr-0 py-5 sticky top-0 h-screen bg-bz-spine">
        <MenuBody {...menu} />
      </aside>

      <div className="flex-1 min-w-0 flex flex-col">
        <header className="chrome no-print sticky top-0 z-30 lg:hidden border-b border-bz-line bg-bz-spine/95 backdrop-blur">
          <div className="flex items-center justify-between gap-3 px-4 h-16">
            <Link to="/app" aria-label={`${brand.name} home`}><Logo word="hidden min-[380px]:flex" /></Link>
            <Link to="/app/inbox" aria-label={`Inbox${unread ? `, ${unread} unread` : ""}`} className={`${iconBtn} relative`} data-testid="topbar-inbox">
              <Bell className="w-5 h-5" strokeWidth={1.75} aria-hidden />
              {unread > 0 && <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-bztag bg-bz-gold text-bz-on-accent text-[10px] font-bold grid place-items-center">{unread > 9 ? "9+" : unread}</span>}
            </Link>
          </div>
        </header>

        {drawer && (
          <div className="lg:hidden fixed inset-0 z-50">
            <button type="button" aria-label="Close menu" className="absolute inset-0 bg-bz-scrim" onClick={() => setDrawer(false)} />
            <div className="chrome absolute left-0 top-0 bottom-0 w-[320px] max-w-[88vw] bg-bz-spine pl-3 pr-0 pt-5 pb-[max(1rem,env(safe-area-inset-bottom))] shadow-float flex flex-col">
              <button type="button" aria-label="Close menu" onClick={() => setDrawer(false)} className={`${iconBtn} absolute right-4 top-4 bg-bz-spine`}>
                <X className="w-5 h-5" strokeWidth={1.75} aria-hidden />
              </button>
              <MenuBody {...menu} onGo={() => setDrawer(false)} />
            </div>
          </div>
        )}

        <main className="flex-1 px-5 md:px-10 lg:px-14 pt-6 md:pt-10 pb-28 lg:pb-16">
          <div className="max-w-[960px] mx-auto">
            {/* The menu stays usable when a screen is loading its code or has crashed. */}
            <ErrorBoundary resetKey={pathname}>
              <Suspense fallback={<div className="min-h-[40vh] grid place-items-center"><Spinner /></div>}>
                <Outlet />
              </Suspense>
            </ErrorBoundary>
          </div>
        </main>

        <nav aria-label="Quick" className="chrome no-print lg:hidden fixed bottom-0 inset-x-0 z-30 bg-bz-spine/95 backdrop-blur border-t border-bz-line pb-[env(safe-area-inset-bottom)]">
          <ul className="max-w-[600px] mx-auto grid grid-cols-5">
            {(plan?.event_day ? EVENT_BAR : BAR).map(({ to, key, label, icon: Icon, end }) => (
              <li key={to}>
                <NavLink to={to} end={end} data-testid={`bar-${key}`}
                  className={({ isActive }) => `relative flex flex-col items-center gap-1 pt-2.5 pb-3 text-[12px] font-semibold ${isActive ? "text-bz-gold" : "text-bz-faint hover:text-bz-ink"}`}>
                  {({ isActive }) => (<>
                    {isActive && <span aria-hidden className="absolute top-0 left-1/2 -translate-x-1/2 w-10 h-[5px] rounded-b-[4px] bg-bz-gold" />}
                    <Icon className="w-5 h-5" strokeWidth={1.6} aria-hidden />{label}
                  </>)}
                </NavLink>
              </li>
            ))}
            <li>
              <button type="button" onClick={() => setDrawer(true)} data-testid="bar-menu"
                className="w-full flex flex-col items-center gap-1 pt-2.5 pb-3 text-[12px] font-semibold text-bz-faint hover:text-bz-ink relative">
                <Menu className="w-5 h-5" strokeWidth={1.75} aria-hidden />Menu
                {unread > 0 && <span className="absolute top-1.5 right-[calc(50%-18px)] w-2 h-2 rounded-full bg-bz-gold" aria-hidden />}
              </button>
            </li>
          </ul>
        </nav>
      </div>
    </div>
  );
}
