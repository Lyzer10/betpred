export type MarketKey =
  | "home_win" | "draw" | "away_win"
  | "over_0.5" | "over_1.5" | "over_2.5" | "over_3.5" | "under_2.5" | "under_3.5"
  | "btts_yes" | "btts_no"
  | "home_1up" | "away_1up" | "home_first" | "away_first"
  | "double_1x" | "double_x2" | "double_12";

export interface MarketPrediction {
  market: MarketKey;
  label: string;
  probability: number;          // final: model blended with bookmaker market
  model_probability: number;
  market_probability: number | null;
  fair_odds: number;
  betpawa_odds: number | null;
}

export interface League { code: string; name: string; country: string }

export const PREMIER_LEAGUE: League = { code: "EPL", name: "Premier League", country: "England" };

export type FormResult = "W" | "D" | "L";

export interface TeamContext {
  position: number;
  teams: number;
  played: number;
  points: number;
  gd: number;
  form: FormResult[];
}

export interface HeadToHead {
  meetings: { date: string; home: string; away: string; score: [number, number] }[];
  home_wins: number; draws: number; away_wins: number;   // from this fixture's home / away team's view
  avg_goals: number; over_2_5: number; btts: number; since: string;
}

export interface MatchContext {
  home: TeamContext | null;
  away: TeamContext | null;
}

export interface BestPick {
  market: MarketKey;
  label: string;
  probability: number;
  odds: number;
  odds_source: "betpawa" | "estimated";
}

export interface LeagueTableRow {
  position: number;
  team: string;
  played: number;
  won: number;
  drawn: number;
  lost: number;
  gf: number;
  ga: number;
  gd: number;
  points: number;
  form: FormResult[];
}

export interface Fixture {
  id: number;
  league?: League;
  mode?: "fresh" | "blended" | "market";   // fresh: Betpawa's current odds without its margin (since 7 Dec 2026); market: calibrated bookmaker consensus (no model edge in that league)
  date: string;
  time: string;
  kickoff_utc: string;
  home: string;
  away: string;
  day: string;                   // match day in the user's time zone (EAT)
  expected_goals: [number, number];
  top_scorelines: { score: string; probability: number }[];
  has_market_odds: boolean;
  markets: MarketPrediction[];
  context?: MatchContext;
  head_to_head?: HeadToHead | null;      // last league meetings (display only)   // absent in data files published before 24 Oct 2026
  odds_source?: "average" | "betpawa";   // "betpawa": football-data had not posted the match yet
  best_pick?: BestPick | null;
}

export interface SlipLeg {
  league?: League;
  date: string;
  time: string;
  kickoff_utc: string;
  home: string;
  away: string;
  market: MarketKey;
  label: string;
  probability: number;
  estimated_odds: number | null;
  betpawa_odds: number | null;
  betpawa_price_id?: string | null;   // Betpawa's id for this price (builds the booking code)
  fair_odds: number;
  price_warning?: boolean;
  won?: boolean | null;
}

export interface ValuePick extends SlipLeg {
  edge: number;
  kelly: number;
}

export interface Slip {
  total_odds: number;
  win_probability: number;
  legs: SlipLeg[];
  odds_source?: "betpawa" | "estimated";
  expected_value?: number;
  kelly?: number;
  price_warning?: boolean;
  booking_code?: string;         // Betpawa booking code, checked to hold exactly these picks
  flexi?: { min_correct: number; probability: number }[];   // SportyBet Flexi: P(at least k of n win)
  locked?: boolean;              // first match under way: frozen and tracked
  final?: boolean;               // from the run shortly before the day's first match: never changes again
  status?: "won" | "lost" | "pending";
  method?: "fresh";
  rules?: "solid_value";         // built under the Solid / Value rules (from 23 Dec 2026)
}

export interface HistoryEntry extends Slip {
  round: string;
  tier: TierName;
  generated_at: string;
  status: "won" | "lost" | "pending";
}

export type TierName = "safe" | "medium" | "big";

export interface BacktestTier {
  slips: number;
  win_rate: number;
  predicted_win_rate: number;
  average_odds: number;
}

export interface Result {
  date: string;
  home: string;
  away: string;
  score: [number, number];
  outcomes: Record<MarketKey, boolean>;
}

export interface TrialLeg {
  match_id?: string;
  league?: League | string;
  date: string;
  time?: string;
  kickoff_utc?: string;
  home: string;
  away: string;
  market: string;
  label: string;
  probability: number;
  raw_probability?: number;
  betpawa_odds: number;
  fair_odds: number;
  trial: true;
  stake_cap: number;
  margin?: number | null;
  won?: boolean | null;
  score?: [number, number];
}

export interface TrialSlip {
  tier?: "trial";
  trial: true;
  stake_cap: number;
  total_odds: number;
  win_probability: number;
  expected_value?: number;
  odds_source?: "betpawa";
  margin?: number | null;
  legs: TrialLeg[];
  locked?: boolean;
  final?: boolean;
  status?: "won" | "lost" | "pending";
  booking_code?: string;
}

export interface DayBets {
  date: string;
  fixtures: number[];
  value_picks: ValuePick[];
  slips: Partial<Record<TierName, Slip>>;
  trial_slip?: TrialSlip | null;
  first_kickoff_utc?: string;
  final?: boolean;               // today's slips are final (placed after the notification)
}

export interface Predictions {
  generated_at: string;
  time_zone: string;
  model: { training_last_date: string; market_blend_model_weight: number; retail_margin: number };
  backtest: Record<TierName, BacktestTier>;
  fixtures: Fixture[];
  days: DayBets[];
  value_rules?: { min_edge: number; min_probability: number };
  history: HistoryEntry[];
  results: Result[];
  tables: Record<string, LeagueTableRow[]>;
  archive: ArchiveDay[];
  live_record: LiveRecord;
  health?: Health;
  clv?: ClvReport;
  realised?: Record<TierName, RealisedTier>;
  simulation?: Simulation;
  value_watch?: ValueWatch;
}

/** Owner 2026-11-27: every final slip "taken" on a simulated Betpawa account at fixed stakes. */
export type SimTier = TierName | "trial";
export interface Simulation {
  start: string; end: string; start_balance: number; stakes: Record<SimTier, number>; bookmaker: "betpawa";
  balance: number; staked: number; returned: number; pending_stake: number; profit: number;
  tiers: Record<SimTier, { slips: number; won: number; lost: number; pending: number; staked: number; returned: number; profit: number }>;
  methods?: Partial<Record<"old" | "new" | "solid_value", { slips: number; won: number; staked: number; profit: number }>>;   // settled slips; solid_value from 23 Dec 2026
  slips: { round: string; tier: SimTier; stake: number; odds: number; status: "won" | "lost" | "pending"; returned: number }[];
}

/** Task 35: Betpawa prices above Betfair Exchange's fair price. Tracked on paper only. */
export interface ValueWatch {
  target: number; found: number; settled: number; won: number; roi: number | null; clv: number | null;
  open: { home: string; away: string; kickoff_utc: string; market: MarketKey; fair_probability: number; odds: number }[];
}

export interface LineupPlayer { name: string; number: string | null; position: string | null; formation_place: number | null }
export interface TeamLineup { formation: string | null; starters: LineupPlayer[]; subs: LineupPlayer[] }
/** Announced line-ups (ESPN), about an hour before kick-off. Display only. */
export interface MatchLineup { league: string; home: string; away: string; kickoff_utc: string; home_lineup: TeamLineup; away_lineup: TeamLineup }

export interface ScheduledMatch { league: string; home: string; away: string; kickoff_utc: string; event_id: string; slug: string }
export interface ExpectedLineup extends TeamLineup { from_match: string }
export interface ScheduleData {
  generated_at: string;
  matches: ScheduledMatch[];
  expected_lineups: Record<string, ExpectedLineup>;
}

export interface ClvSummary { legs: number; mean_clv: number; beat_close: number; moved_against: number }
/** Price tracking: published Betpawa price vs the last price before kick-off. */
export type ClvReport = { legs: 0 } | (ClvSummary & {
  league: Record<string, ClvSummary>; market: Record<string, ClvSummary>; tier: Record<string, ClvSummary>;
});

export interface RealisedTier { settled: number; won: number; predicted: number; profit: number; roi: number | null }

export type PairStatus = "ok" | "watch" | "paused" | "insufficient";
/** One league x bet type: our published chances vs what happened. */
export interface PairCheck { league: string; market: MarketKey; n: number; predicted: number; actual: number; z: number; status: PairStatus }

export type HealthStatus = "ok" | "watch" | "warning" | "insufficient";

export interface Health {
  status: HealthStatus;
  stake_factor: number;          // multiply every recommended stake by this
  checks: { name: string; status: HealthStatus; detail: string }[];
  pairs?: PairCheck[];            // every published prediction; "paused" pairs are kept out of slips
  slip_legs?: PairCheck[];        // only the legs put in slips (shown, no action)
  /** Task 30: one slips check per tier; a tier's warning halves only that tier (Trial: shown only). */
  tiers?: Partial<Record<TierName | "trial", TierCheck>>;
}

export interface TierCheck { status: HealthStatus; stake_factor: number; settled: number; won: number; expected: number; z: number | null; roi: number | null }

export interface ArchiveDay { date: string; fixtures: number; settled: number }

export interface LiveRecord {
  matches: number;
  result_hit_rate?: number;
  log_loss?: number | null;
  market_log_loss?: number | null;
  confident_picks?: number;
  confident_hit_rate?: number | null;
  value_bets?: number;
  value_bets_won?: number;
  value_roi?: number | null;
}

export interface ArchivedFixture {
  league?: League;
  date: string;
  time: string;
  kickoff_utc: string;
  home: string;
  away: string;
  expected_goals: [number, number];
  markets: { market: MarketKey; label: string; probability: number; market_probability: number | null; betpawa_odds?: number | null }[];
  result?: { score: [number, number]; outcomes: Record<MarketKey, boolean> };
  context?: MatchContext;
  head_to_head?: HeadToHead | null;
  best_pick?: BestPick | null;
  top_scorelines?: { score: string; probability: number }[];
  has_market_odds?: boolean;
  day?: string;
}

export interface ArchiveSnapshot {
  date: string;
  generated_at: string;
  fixtures: ArchivedFixture[];
  slips: Partial<Record<TierName, Slip>>;
  trial_slip?: TrialSlip | null;
}

export interface SavedPick {
  id: string;
  fixtureKey: string;           // date|home|away
  date: string;
  home: string;
  away: string;
  market: MarketKey;
  label: string;
  probability: number;
  odds: number;
  stake: number;                // TSh
  savedAt: string;
}
