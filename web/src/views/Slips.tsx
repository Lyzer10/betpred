import { useState } from "react";
import { BOOKMAKERS, type Bookmaker, DEFAULT_STAKING, type Ledger, type PlacedBet, type StakingSettings, newId, settledSlips, summarise } from "../ledger";
import { STAKING, VALUE_EDGE, edge, legTeam, odds, pct, recommendedStake, timeLabel, tsh, useArchive } from "../lib";
import { localDay } from "../matchData";
import type { ArchiveSnapshot, DayBets, Predictions, ScheduledMatch, Slip, SlipLeg, TierName, TrialLeg, TrialSlip } from "../types";
import { Flag, TeamBadge } from "../badges";
import { explainPick } from "../explain";
import { LiveLeg, SlipLivePill, useSlipLive } from "../components/LiveScore";
import { type Fixture, PREMIER_LEAGUE } from "../types";
import { Card, DateStrip, todayIso, Empty, OddsInput, SectionTitle, Segmented, Stat, StatusPill, TIERS, VerdictBadge, parseOdds, tierInfo } from "../ui";

const named = (leg: { label: string; home: string; away: string }) =>
  leg.label.replace("Home", leg.home).replace("Away", leg.away);

function LegBadge({ leg }: { leg: SlipLeg }) {
  const side = legTeam(leg);
  if (side) {
    const team = leg[side];
    return (
      <span className="inline-flex h-[26px] w-[26px] shrink-0 items-center justify-center rounded-full bg-white/90 p-0.5">
        <TeamBadge team={team} size={22} alt={`${team} badge`} />
      </span>
    );
  }
  return (
    <span className="relative h-[26px] w-[26px] shrink-0">
      <span className="absolute right-0 top-[3px] inline-flex rounded-full bg-white/90 p-0.5">
        <TeamBadge team={leg.away} size={16} alt={`${leg.away} badge`} />
      </span>
      <span className="absolute left-0 top-[3px] z-10 inline-flex rounded-full bg-white/90 p-0.5">
        <TeamBadge team={leg.home} size={16} alt={`${leg.home} badge`} />
      </span>
    </span>
  );
}

/** Today's slips after kick-off: live state until the official result settles them. */
function PastLiveStatus({ legs }: { legs: { home: string; away: string; market: SlipLeg["market"] | string }[] }) {
  const live = useSlipLive(legs);
  if (!live) return <PastSlipStatus status="pending" />;
  if (live.status === "live") return <span data-slip-live="live" className="past-slip-status past-slip-status-pending">● Live · {live.won}/{live.total} won</span>;
  return <PastSlipStatus status={live.status} />;
}

function PastSlipStatus({ status }: { status: "won" | "lost" | "pending" }) {
  const content = status === "won" ? ["✓", "Won"] : status === "lost" ? ["✕", "Lost"] : ["•", "Pending"];
  return (
    <span className={`past-slip-status past-slip-status-${status}`}>
      <span aria-hidden>{content[0]}</span>{content[1]}
    </span>
  );
}

/** Preview until the final run shortly before the day's first match; then final, ready to place. */
function DayStatus({ day }: { day: DayBets }) {
  if (!day.first_kickoff_utc || !Object.keys(day.slips).length) return null;
  const first = timeLabel(day.first_kickoff_utc);
  const finalAround = timeLabel(new Date(Date.parse(day.first_kickoff_utc) - 45 * 60_000).toISOString());
  return (
    <div data-day-status className={`mb-3 inline-flex rounded-full px-3.5 py-1.5 text-xs ${day.final ? "bg-good/15 text-good-ink" : "bg-surface-2 text-ink-2"}`}>
      {day.final
        ? <><span className="font-semibold">✓ Final slips.</span>&nbsp;{Date.parse(day.first_kickoff_utc) > Date.now() ? `First match ${first}` : "Live"}</>
        : <><span className="font-semibold">Preview.</span>&nbsp;Final at {finalAround} · first match {first}</>}
    </div>
  );
}

/** Where each tier is usually placed; changeable when recording the bet. */
const DEFAULT_BOOKMAKER: Record<TierName, Bookmaker> = { safe: "betpawa", medium: "betpawa", big: "sportybet" };


// ---- Record a placed bet -------------------------------------------------------

function PlaceForm({ tier, slip, day, total, balances, stakeFactor, staking, onPlace, onCancel }: {
  tier: TierName; slip: Slip; day: string; total: number; balances: Record<Bookmaker, number>; stakeFactor: number;
  staking?: StakingSettings;
  onPlace: (bet: PlacedBet) => void; onCancel: () => void;
}) {
  const [bookmaker, setBookmaker] = useState<Bookmaker>(DEFAULT_BOOKMAKER[tier]);
  const suggested = Math.floor(recommendedStake(balances[bookmaker], slip.win_probability, total, { tier, warning: slip.price_warning, staking })
    * stakeFactor / STAKING.roundTo) * STAKING.roundTo;
  const [stakeText, setStakeText] = useState("");
  const [oddsText, setOddsText] = useState("");
  const [flexiK, setFlexiK] = useState<number | null>(null);
  const [toWinText, setToWinText] = useState("");
  const stake = Math.round(Number(stakeText) || suggested);
  const placedOdds = parseOdds(oddsText) ?? total;
  const flexi = slip.flexi?.find((f) => f.min_correct === flexiK);
  const toWin = Number(toWinText) || 0;
  const flexiEdge = flexi && toWin > 0 && stake > 0 ? (flexi.probability * toWin) / stake - 1 : null;
  const ready = stake > 0 && (!flexi || toWin > 0);
  return (
    <div className="space-y-3 border-t border-border/60 bg-surface px-5 py-4">
      <div className="text-sm font-semibold">Record this bet</div>
      <div className="text-xs font-medium text-ink-2">Where did you place it?</div>
      <Segmented options={(Object.keys(BOOKMAKERS) as Bookmaker[]).map((b) => ({ id: b, label: BOOKMAKERS[b] }))}
        value={bookmaker} onChange={(b) => { setBookmaker(b); setFlexiK(null); setStakeText(""); }} />
      <div className="text-xs font-medium text-ink-2">How much did you stake?</div>
      <div className="grid grid-cols-2 gap-2">
        <label className="rounded-xl bg-surface-2 px-3 py-2 text-[11px] text-ink-3">Stake (TSh)
          <input inputMode="numeric" aria-label="Stake in TSh" placeholder={String(suggested || 0)}
            className="block w-full bg-transparent text-base font-bold text-ink outline-none" value={stakeText} onChange={(e) => setStakeText(e.target.value)} />
          {suggested > 0 && !stakeText && <span className="block text-[10px] text-ink-3">recommended</span>}
        </label>
        <label className="rounded-xl bg-surface-2 px-3 py-2 text-[11px] text-ink-3">Total odds on {BOOKMAKERS[bookmaker]}
          <input inputMode="decimal" aria-label="Total odds as placed" placeholder={odds(total)}
            className="block w-full bg-transparent text-base font-bold text-ink outline-none" value={oddsText} onChange={(e) => setOddsText(e.target.value)} />
        </label>
      </div>
      {bookmaker === "sportybet" && (slip.flexi?.length ?? 0) > 0 && (
        <div className="space-y-2">
          <div className="text-[11px] text-ink-3">Flexi (SportyBet)</div>
          <Segmented options={[{ id: "none", label: "Off" }, ...slip.flexi!.map((f) => ({ id: String(f.min_correct), label: `${f.min_correct} of ${slip.legs.length}` }))]}
            value={flexiK === null ? "none" : String(flexiK)} onChange={(id) => setFlexiK(id === "none" ? null : Number(id))} />
          {flexi && (
            <label className="block rounded-xl bg-surface-2 px-3 py-2 text-[11px] text-ink-3">"To Win" shown by SportyBet (TSh)
              <input inputMode="numeric" aria-label="Flexi To Win amount" className="block w-full bg-transparent text-base font-bold text-ink outline-none"
                value={toWinText} onChange={(e) => setToWinText(e.target.value)} />
            </label>
          )}
          {flexi && (
            <p className="text-xs text-ink-2">
              Chance at least {flexi.min_correct} of {slip.legs.length} win: <b>{pct(flexi.probability)}</b>
              {flexiEdge !== null && <> · {flexiEdge >= VALUE_EDGE ? <b className="text-good-ink">✓ worth it ({pct(flexiEdge, 1)})</b> : <b className="text-critical-ink">✕ payout too low ({pct(flexiEdge, 1)})</b>}</>}
            </p>
          )}
        </div>
      )}
      {balances[bookmaker] > 0 ? (
        stake > 0 && (
          <p className="text-xs text-ink-2">
            {BOOKMAKERS[bookmaker]} balance: {tsh(balances[bookmaker])} → <b className="text-ink">{tsh(balances[bookmaker] - stake)}</b> after this bet
            {" "}(wins return {tsh(flexi ? toWin : stake * placedOdds)}).
          </p>
        )
      ) : (
        <p className="text-xs text-warning-ink">Your {BOOKMAKERS[bookmaker]} balance isn't set yet: set it in Money so this bet is counted there.</p>
      )}
      <div className="flex gap-2">
        <button onClick={onCancel} className="flex-1 rounded-xl bg-surface-2 py-2.5 text-sm font-semibold text-ink-2">Cancel</button>
        <button disabled={!ready} className="flex-[2] btn-primary rounded-xl py-2.5 text-sm font-semibold disabled:opacity-40"
          onClick={() => onPlace({
            id: newId(), type: "bet", placedAt: new Date().toISOString(), day, bookmaker, tier, stake,
            odds: placedOdds, winProbability: slip.win_probability,
            flexi: flexi ? { minCorrect: flexi.min_correct, toWin } : undefined,
            legs: slip.legs.map((l) => ({ home: l.home, away: l.away, date: l.date, market: l.market, label: named(l), probability: l.probability })),
          })}>Save: {stake > 0 ? tsh(stake) : "?"} on {BOOKMAKERS[bookmaker]}</button>
      </div>
    </div>
  );
}

// ---- Accumulator card ------------------------------------------------------------

/** Betpawa booking code: copy it, then Betpawa → Betslip → "Load Betslip" → paste. */
function BookingCode({ code }: { code: string }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(code);
    } catch {
      const area = document.createElement("textarea");   // older phones: copy without the Clipboard API
      area.value = code;
      document.body.appendChild(area);
      area.select();
      document.execCommand("copy");
      area.remove();
    }
    setCopied(true);
    window.setTimeout(() => setCopied(false), 2000);
  };
  return (
    <div data-booking-code className="flex items-center justify-between gap-3 border-t border-border/60 px-5 py-3">
      <div className="min-w-0">
        <div className="text-[11px] text-ink-3">Betpawa code · Load Betslip</div>
        <div className="font-mono text-lg font-bold tracking-wider">{code}</div>
      </div>
      <button onClick={copy} className="btn-primary shrink-0 rounded-full px-5 py-2 text-sm font-semibold">
        {copied ? "✓ Copied" : "Copy"}
      </button>
    </div>
  );
}

function SlipCard({ tier, slip, day, balances, placed, stakeFactor, staking, fixtures, onPlace }: {
  tier: TierName; slip: Slip; day: string; balances: Record<Bookmaker, number>; placed: boolean; stakeFactor: number;
  staking?: StakingSettings; fixtures: Fixture[];
  onPlace: (bet: PlacedBet) => void;
}) {
  const [entered, setEntered] = useState<Record<number, string>>({});
  const [placing, setPlacing] = useState(false);
  const [open, setOpen] = useState<Record<number, boolean>>({});
  const prices = slip.legs.map((leg, i) => leg.betpawa_odds ?? parseOdds(entered[i] ?? ""));
  const complete = prices.every((p) => p != null);
  const total = complete ? prices.reduce<number>((a, b) => a * (b as number), 1) : 0;
  const bookmaker = DEFAULT_BOOKMAKER[tier];
  const stake = complete ? Math.floor(recommendedStake(balances[bookmaker], slip.win_probability, total, { tier, warning: slip.price_warning, staking })
    * stakeFactor / STAKING.roundTo) * STAKING.roundTo : 0;
  const hasValue = complete && edge(slip.win_probability, total) >= VALUE_EDGE;
  const liveSlip = useSlipLive(slip.legs);
  return (
    <Card className="overflow-hidden">
      <div data-current-slip-hero className="slip-hero px-5 pb-5 pt-4">
        <div className="flex items-center justify-between text-xs opacity-70">
          <span>{tierInfo(tier, day).range}</span>
          {slip.locked && (liveSlip ? <SlipLivePill legs={slip.legs} />
            : <span className="rounded-full bg-surface-2 px-2 py-0.5 font-semibold">Locked · in play</span>)}
          {!slip.locked && slip.final && <span className="rounded-full bg-good/15 px-2 py-0.5 font-semibold text-good-ink">✓ Final</span>}
        </div>
        <div className="mt-3 flex items-end justify-between">
          <div>
            <div className="text-5xl font-extrabold tracking-tight">{pct(slip.win_probability)}</div>
            <div className="mt-1 text-xs opacity-70">chance all {slip.legs.length} win</div>
          </div>
          <div className="text-right">
            <div className="text-2xl font-bold">{complete ? odds(total) : "–"}</div>
            <div className="mt-1 text-xs opacity-70">Betpawa odds</div>
          </div>
        </div>
      </div>
      <ul>
        {slip.legs.map((leg, i) => {
          const fixture = fixtures.find((f) => f.home === leg.home && f.away === leg.away);
          const why = fixture ? explainPick(leg.market, fixture) : [];
          return (
            <li key={i} data-slip-leg data-market={leg.market} className="border-t border-border/60 first:border-t-0">
              <div className="flex items-center gap-3 px-5 py-3.5">
                <button className="flex min-w-0 flex-1 items-center gap-3 text-left" disabled={!why.length}
                  onClick={() => setOpen({ ...open, [i]: !open[i] })} aria-expanded={!!open[i]} aria-label={`Why ${named(leg)}`}>
                  <LegBadge leg={leg} />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-1.5 text-sm font-semibold">
                      <span className="truncate">{named(leg)}</span>
                      {why.length > 0 && <span className="shrink-0 text-[10px] font-semibold text-accent">{open[i] ? "▴ why" : "▾ why"}</span>}
                    </div>
                    <div className="flex items-center gap-1.5 truncate text-xs text-ink-3">
                      <Flag country={(leg.league ?? PREMIER_LEAGUE).country} width={15} />
                      <span className="truncate">{leg.home} v {leg.away} · {timeLabel(leg.kickoff_utc)} · {pct(leg.probability)}</span>
                    </div>
                    <div className="mt-1 empty:hidden"><LiveLeg home={leg.home} away={leg.away} market={leg.market} /></div>
                  </div>
                </button>
                {slip.locked && leg.won != null ? <StatusPill status={leg.won ? "won" : "lost"} />
                  : leg.betpawa_odds != null ? <span className="text-base font-bold">{odds(leg.betpawa_odds)}</span>
                  : <OddsInput label={`Odds for ${named(leg)}`} placeholder="Odds" value={entered[i] ?? ""} onChange={(v) => setEntered({ ...entered, [i]: v })} />}
              </div>
              {open[i] && (
                <ul className="mx-5 mb-3.5 space-y-1 rounded-xl bg-surface-2 px-3.5 py-2.5 text-xs leading-relaxed text-ink-2">
                  {why.map((line) => <li key={line}>• {line}</li>)}
                </ul>
              )}
            </li>
          );
        })}
      </ul>

      {slip.booking_code && !slip.locked && <BookingCode code={slip.booking_code} />}

      {(slip.flexi?.length ?? 0) > 0 && (
        <div className="border-t border-border/60 px-5 py-3 text-xs text-ink-2">
          <span className="font-semibold text-ink">SportyBet Flexi:</span>{" "}
          {slip.flexi!.map((f) => `${f.min_correct} of ${slip.legs.length} → ${pct(f.probability)}`).join(" · ")}
        </div>
      )}

      <div className="bg-surface-2/60 px-5 py-3.5">
        {!complete ? (
          <span className="text-xs text-ink-3">One pick has no Betpawa price: type it.</span>
        ) : (
          <div className="flex items-center justify-between gap-3">
            <div>
              {stake > 0 ? (
                <>
                  <div className="text-[11px] text-ink-3">Stake on {BOOKMAKERS[bookmaker]}</div>
                  <div className="text-base font-bold">{tsh(stake)}</div>
                  <div className="text-[11px] text-ink-3">returns {tsh(stake * total)}</div>
                </>
              ) : (
                <div className="text-xs text-ink-3">
                  {!hasValue ? "Odds too low: skip it."
                    : balances[bookmaker] > 0 ? `Stake under TSh ${STAKING.minStake}: skip or bet the minimum.`
                    : `Set your ${BOOKMAKERS[bookmaker]} balance in Money.`}
                </div>
              )}
            </div>
            <VerdictBadge probability={slip.win_probability} odds={total} />
          </div>
        )}
        {slip.price_warning && complete && (
          <p className="mt-2 text-[11px] text-warning-ink">⚠ One price is well above other bookmakers: check team news. Stake halved.</p>
        )}
      </div>

      {!slip.locked && complete && !placing && (
        <button onClick={() => setPlacing(true)} disabled={placed}
          className="w-full border-t border-border/60 py-3.5 text-sm font-semibold text-accent disabled:text-good-ink">
          {placed ? "✓ Recorded in Money" : "I placed this bet"}
        </button>
      )}
      {placing && (
        <PlaceForm tier={tier} slip={slip} day={day} total={total} balances={balances} stakeFactor={stakeFactor} staking={staking}
          onCancel={() => setPlacing(false)} onPlace={(bet) => { onPlace(bet); setPlacing(false); }} />
      )}
    </Card>
  );
}

// ---- Trial slip card (separate from main tiers; never linked to Money or notifications) ----

function trialLegTeam(market: string): "home" | "away" | null {
  if (market.startsWith("home_") || market.includes("_home_") || market.endsWith("_home") || market === "dc1up_1x") return "home";
  if (market.startsWith("away_") || market.includes("_away_") || market.endsWith("_away") || market === "dc1up_x2") return "away";
  return null;
}

function TrialLegBadge({ leg }: { leg: TrialLeg }) {
  const side = trialLegTeam(leg.market);
  if (side) {
    const team = leg[side];
    return (
      <span className="inline-flex h-[26px] w-[26px] shrink-0 items-center justify-center rounded-full bg-white/90 p-0.5">
        <TeamBadge team={team} size={22} alt={`${team} badge`} />
      </span>
    );
  }
  return (
    <span className="relative h-[26px] w-[26px] shrink-0">
      <span className="absolute right-0 top-[3px] inline-flex rounded-full bg-white/90 p-0.5">
        <TeamBadge team={leg.away} size={16} alt={`${leg.away} badge`} />
      </span>
      <span className="absolute left-0 top-[3px] z-10 inline-flex rounded-full bg-white/90 p-0.5">
        <TeamBadge team={leg.home} size={16} alt={`${leg.home} badge`} />
      </span>
    </span>
  );
}

function TrialSlipCard({ slip, past = false }: { slip: TrialSlip; past?: boolean }) {
  const capPct = `${Math.round((slip.stake_cap || 0.01) * 100)}%`;
  const status = slip.status ?? (
    slip.legs.some((l) => l.won === false) ? "lost"
    : slip.legs.length > 0 && slip.legs.every((l) => l.won === true) ? "won"
    : "pending"
  );

  return (
    <Card data-trial-slip className="overflow-hidden">
      <div className="slip-hero px-5 pb-4 pt-4">
        <div className="flex items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-2">
            <span className="rounded-full bg-surface-2 px-2.5 py-0.5 font-semibold text-ink">Trial</span>
            <span className="opacity-70">2–4 matches · odds 3.0–5.0</span>
          </div>
          {status !== "pending" ? (
            <PastSlipStatus status={status} />
          ) : past || slip.locked ? (
            <PastLiveStatus legs={slip.legs} />
          ) : slip.final ? (
            <span className="rounded-full bg-good/15 px-2 py-0.5 font-semibold text-good-ink">✓ Final</span>
          ) : (
            <span className="rounded-full bg-surface-2 px-2 py-0.5 font-semibold text-ink-2">Preview</span>
          )}
        </div>
        <div className="mt-3 flex items-end justify-between">
          <div>
            <div className="text-4xl font-extrabold tracking-tight">{pct(slip.win_probability)}</div>
            <div className="mt-1 text-xs opacity-70">chance all {slip.legs.length} win</div>
          </div>
          <div className="text-right">
            <div className="text-2xl font-bold">{odds(slip.total_odds)}</div>
            <div className="mt-1 text-xs opacity-70">Betpawa odds</div>
          </div>
        </div>
      </div>

      <div className="border-t border-border/60 bg-surface-2/60 px-5 py-2.5 text-xs text-ink-2">
        <div className="font-semibold text-ink">Testing new markets. Not proven.</div>
        <div className="mt-0.5 text-ink-3">Max stake {capPct} of balance · separate from main slips</div>
      </div>

      <ul>
        {slip.legs.map((leg, i) => {
          const country = typeof leg.league === "object" && leg.league ? leg.league.country : "";
          const legStatus = leg.won === true ? "won" : leg.won === false ? "lost" : "pending";
          return (
            <li key={i} data-trial-leg data-leg-status={legStatus} className="border-t border-border/60 px-5 py-3.5">
              <div className="flex items-center gap-3">
                <TrialLegBadge leg={leg} />
                <div className="min-w-0 flex-1">
                  <div className="flex min-w-0 items-center gap-2">
                    <span className="truncate text-sm font-semibold">{named(leg)}</span>
                    {(past || leg.won != null) && <StatusPill status={legStatus} />}
                  </div>
                  {leg.won == null && <div className="mt-1 empty:hidden"><LiveLeg home={leg.home} away={leg.away} market={leg.market} /></div>}
                  {leg.score ? (
                    <div className="mt-0.5 truncate text-xs font-semibold text-ink-2">
                      {leg.home} {leg.score[0]}–{leg.score[1]} {leg.away}
                    </div>
                  ) : null}
                  <div className="mt-0.5 flex items-center gap-1.5 truncate text-xs text-ink-3">
                    {country && <Flag country={country} width={15} />}
                    <span className="truncate">
                      {leg.home} v {leg.away}
                      {leg.kickoff_utc ? ` · ${timeLabel(leg.kickoff_utc)}` : ""} · {pct(leg.probability)}
                    </span>
                  </div>
                </div>
                <span className="shrink-0 text-base font-bold">{odds(leg.betpawa_odds)}</span>
              </div>
            </li>
          );
        })}
      </ul>
      {slip.booking_code && !slip.locked && !past && <BookingCode code={slip.booking_code} />}
    </Card>
  );
}

// ---- Days ------------------------------------------------------------------------

function UpcomingDay({ day, data, ledger, onPlace }: { day: DayBets; data: Predictions; ledger: Ledger; onPlace: (bet: PlacedBet) => void }) {
  const tiers = (["safe", "medium", "big"] as TierName[]).filter((t) => day.slips[t]);
  // Owner 2026-11-23: Trial is the first tab; Solid (was Safe) stays the one opened by default.
  const tabs: (TierName | "trial")[] = [...(day.trial_slip ? ["trial" as const] : []), ...tiers];
  const [tab, setTab] = useState<TierName | "trial">(tiers[0] ?? "safe");
  const balances = Object.fromEntries((Object.keys(BOOKMAKERS) as Bookmaker[])
    .map((b) => [b, summarise(ledger, b, data.results).balance])) as Record<Bookmaker, number>;
  const placedKey = (t: TierName) => ledger.entries.some((e) => e.type === "bet" && e.day === day.date && e.tier === t);
  const settled = settledSlips(ledger, data.results);
  const staking = { ...(ledger.staking ?? DEFAULT_STAKING), pilot: settled < STAKING.pilotSlips };
  if (!tiers.length) {
    return (
      <div className="space-y-3">
        <Empty>No Solid or Value slip today: not enough strong picks.</Empty>
        {day.trial_slip && <TrialSlipCard slip={day.trial_slip} />}
      </div>
    );
  }
  const tabBar = <Segmented options={tabs.map((t) => ({ id: t, label: t === "trial" ? "Trial" : TIERS[t].title }))} value={tab} onChange={setTab} />;
  if (tab === "trial" && day.trial_slip) {
    return (
      <div className="space-y-3">
        {tabBar}
        <TrialSlipCard slip={day.trial_slip} />
      </div>
    );
  }
  const tier = tab === "trial" ? tiers[0] : tab;
  const record = data.backtest[tier];
  // Owner 2026-12-23: a slip is skipped, never loosened, when there are not enough strong picks.
  const skipped = (["safe", "medium"] as TierName[]).filter((t) => !day.slips[t]);
  return (
    <div className="space-y-3">
      {tabBar}
      {skipped.map((t) => <p key={t} data-skipped-tier={t} className="px-2 text-xs text-ink-3">No {TIERS[t].title} slip today: not enough strong picks.</p>)}
      <SlipCard key={`${day.date}-${tier}`} tier={tier} slip={day.slips[tier]!} day={day.date} balances={balances}
        placed={placedKey(tier)} stakeFactor={Math.min(data.health?.stake_factor ?? 1, data.health?.tiers?.[tier]?.stake_factor ?? 1)} staking={staking} fixtures={data.fixtures} onPlace={onPlace} />
      {record && (
        <Card data-track-record className="grid grid-cols-3 gap-2 px-5 py-3.5">
          <Stat label="Past wins" value={pct(record.win_rate, 1)} sub={`${record.slips} days`} />
          <Stat label="We predicted" value={pct(record.predicted_win_rate, 1)} />
          <Stat label="Avg odds" value={odds(record.average_odds)} />
        </Card>
      )}
      <p className="px-2 text-xs text-ink-3">
        Stake: {ledger.staking?.mode === "fixed" ? `fixed ${tsh(ledger.staking.fixed)}`
          : ledger.staking?.mode === "percent" ? `${ledger.staking.percent}% of balance`
          : `¼ Kelly, max ${pct(STAKING.maxTier[tier])} of ${BOOKMAKERS[DEFAULT_BOOKMAKER[tier]]}`}
        {staking.pilot && <> · Pilot: max {pct(STAKING.pilotCap)} ({settled}/{STAKING.pilotSlips} slips)</>}
      </p>
    </div>
  );
}

function PastDay({ snapshot }: { snapshot: ArchiveSnapshot }) {
  const tiers = (["safe", "medium", "big"] as TierName[]).filter((t) => snapshot.slips[t]);
  const [open, setOpen] = useState<Record<TierName, boolean>>({ safe: false, medium: false, big: false });
  if (!tiers.length && !snapshot.trial_slip) return <Empty>No accumulators were offered this day.</Empty>;
  return (
    <div className="space-y-3">
      {snapshot.trial_slip && <TrialSlipCard slip={snapshot.trial_slip} past />}
      {tiers.map((t) => {
        const slip = snapshot.slips[t]!;
        const status = slip.status ?? "pending";
        const won = slip.legs.filter((leg) => leg.won === true).length;
        const settled = slip.legs.filter((leg) => leg.won != null).length;
        const minimum = t === "big" && slip.flexi?.length
          ? Math.min(...slip.flexi.map((option) => option.min_correct))
          : null;
        const flexiPaid = minimum == null || settled < slip.legs.length ? null : won >= minimum;
        return (
          <Card key={t} data-past-slip className="overflow-hidden">
            <button data-past-slip-header className="past-slip-card block w-full px-5 pb-5 pt-4 text-left"
              aria-expanded={open[t]} aria-controls={`past-${t}-legs`} onClick={() => setOpen({ ...open, [t]: !open[t] })}>
              <div className="flex items-center justify-between gap-3 text-xs">
                <span className="opacity-70">{tierInfo(t, snapshot.date).range}</span>
                {status === "pending" ? <PastLiveStatus legs={slip.legs} /> : <PastSlipStatus status={status} />}
              </div>
              <div className="mt-3 flex items-end justify-between gap-4">
                <div>
                  <div className="text-xl font-bold">{tierInfo(t, snapshot.date).title} slip</div>
                  <div className="mt-1 text-xs opacity-70">{open[t] ? "Tap to hide results" : "Tap to see every result"}</div>
                </div>
                <div className="text-right">
                  <div className="text-2xl font-bold">{odds(slip.total_odds)}</div>
                  <div className="mt-1 text-xs opacity-70">{pct(slip.win_probability)} predicted</div>
                </div>
              </div>
            </button>
            {open[t] && (
              <div id={`past-${t}-legs`}>
                <ul>
                  {slip.legs.map((leg, i) => {
                    const fixture = snapshot.fixtures.find((item) => item.home === leg.home && item.away === leg.away);
                    const legStatus = leg.won === true ? "won" : leg.won === false ? "lost" : "pending";
                    return (
                      <li key={i} data-past-leg data-leg-status={legStatus}
                        className="border-t border-border/60 px-5 py-3.5 first:border-t-0">
                        <div className="flex items-center gap-3">
                          <LegBadge leg={leg} />
                          <div className="min-w-0 flex-1">
                            <div className="flex min-w-0 items-center gap-2">
                              <span className="truncate text-sm font-semibold">{named(leg)}</span>
                              <StatusPill status={legStatus} />
                            </div>
                            {!fixture?.result && leg.won == null && (
                              <div className="mt-1"><LiveLeg home={leg.home} away={leg.away} market={leg.market} /></div>
                            )}
                            {fixture?.result ? (
                              <div data-final-score className="mt-1 truncate text-xs font-semibold text-ink-2">
                                {leg.home} {fixture.result.score[0]}–{fixture.result.score[1]} {leg.away}
                              </div>
                            ) : (
                              <div className="mt-1 truncate text-xs text-ink-3">{leg.home} v {leg.away}</div>
                            )}
                            <div className="mt-1 truncate text-[11px] text-ink-3">
                              {timeLabel(leg.kickoff_utc)} · {pct(leg.probability)} · Betpawa {leg.betpawa_odds != null ? odds(leg.betpawa_odds) : "–"}
                            </div>
                          </div>
                        </div>
                      </li>
                    );
                  })}
                </ul>
                {minimum != null && (
                  <div className="border-t border-border/60 bg-surface-2 px-5 py-3 text-xs text-ink-2">
                    <span className="font-semibold text-ink">SportyBet Flexi:</span>{" "}
                    {won} of {slip.legs.length} won · Flexi {minimum} of {slip.legs.length}: {flexiPaid == null ? "pending" : flexiPaid ? "would have paid" : "would not have paid"}
                  </div>
                )}
              </div>
            )}
          </Card>
        );
      })}
    </div>
  );
}

function ArchivedDay({ date }: { date: string }) {
  const snapshot = useArchive(date);
  return snapshot ? <PastDay snapshot={snapshot} /> : <p className="mt-6 text-center text-sm text-ink-3">Loading…</p>;
}

export function Slips({ data, ledger, day: selected, dates, schedule, markers, onSelectDay, onPlace, onOpenMoney }: {
  data: Predictions; ledger: Ledger; day: string; dates: string[]; schedule: ScheduledMatch[];
  markers: Record<string, "won" | "lost" | "mixed" | "pending">; onSelectDay: (day: string) => void;
  onPlace: (bet: PlacedBet) => void; onOpenMoney: () => void;
}) {
  const today = todayIso();
  const upcoming = new Map(data.days.map((d) => [d.date, d]));
  const needsBalance = !ledger.start.betpawa && !ledger.start.sportybet;
  const health = data.health;
  const archived = (data.archive ?? []).some((item) => item.date === selected);
  const hasScheduled = schedule.some((match) => localDay(match.kickoff_utc) === selected);

  return (
    <div>
      {/* Only when something needs action (stakes halved); "on watch" stays on the Record page. */}
      {health?.status === "warning" && (
        <Card className="mb-4 bg-critical/10 px-5 py-4">
          <div className="text-sm font-semibold text-critical-ink">⚠ Model under review: stakes halved</div>
          <div className="mt-1 text-xs text-ink-2">
            {health.checks.filter((c) => c.status === "warning").map((c) => c.detail).join(" · ")}
          </div>
        </Card>
      )}
      <div className="mb-4"><DateStrip dates={dates} selected={selected} markers={markers} onSelect={onSelectDay} /></div>

      {needsBalance && (
        <button onClick={onOpenMoney} className="mb-4 block w-full text-left">
          <Card className="px-5 py-4">
            <div className="text-sm font-semibold">Set your Betpawa and SportyBet balances</div>
            <div className="text-xs text-ink-3">To see stakes · Open Money ›</div>
          </Card>
        </button>
      )}

      {upcoming.has(selected) && (
        <>
          <SectionTitle aside={`${upcoming.get(selected)!.fixtures.length} matches`}>Accumulators</SectionTitle>
          <DayStatus day={upcoming.get(selected)!} />
          <UpcomingDay key={selected} day={upcoming.get(selected)!} data={data} ledger={ledger} onPlace={onPlace} />
        </>
      )}
      {!upcoming.has(selected) && archived && (
        <>
          <SectionTitle aside={selected === today ? "results update after the games" : undefined}>{selected === today ? "Today's slips" : "Slips that day"}</SectionTitle>
          <ArchivedDay key={selected} date={selected} />
        </>
      )}
      {!upcoming.has(selected) && !archived && hasScheduled && <Empty>Slips appear on the morning of the match day.</Empty>}
      {!upcoming.has(selected) && !archived && !hasScheduled && <Empty>No matches</Empty>}
    </div>
  );
}
