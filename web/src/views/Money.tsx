import { useEffect, useState } from "react";
import { currentPushCode, enablePush, pushSupported } from "../push";
import { LiveLeg, SlipLivePill, useSlipLive } from "../components/LiveScore";
import { BOOKMAKERS, type Bookmaker, DEFAULT_STAKING, type Ledger, type PlacedBet, type StakingMode, type Transfer, betStatus, isBet, isTransfer, newId, payout, settledSlips, summarise } from "../ledger";
import { STAKING, losingStreakChance, odds, pct, tsh } from "../lib";
import type { Result, SimTier, Simulation } from "../types";
import { Card, type DateMarker, DateStrip, Empty, SectionTitle, Segmented, Stat, StatusPill, TIERS, tierInfo } from "../ui";

/** Solid-slip chance from the backtest (42% shown, 46% won; the lower one), used for the risk estimate. */
const SAFE_WIN_RATE = 0.42;
const BETS_PER_MONTH = 30;

function StakingCard({ ledger, balance, pilotSettled, onChange }: { ledger: Ledger; balance: number; pilotSettled: number; onChange: (ledger: Ledger) => void }) {
  const staking = ledger.staking ?? DEFAULT_STAKING;
  const [text, setText] = useState(String(staking.mode === "fixed" ? staking.fixed : staking.percent));
  const setMode = (mode: StakingMode) => {
    onChange({ ...ledger, staking: { ...staking, mode } });
    setText(String(mode === "fixed" ? staking.fixed : staking.percent));
  };
  const save = (value: string) => {
    setText(value);
    const number = Number(value.replace(/[^\d.]/g, ""));
    if (!(number > 0)) return;
    if (staking.mode === "fixed") onChange({ ...ledger, staking: { ...staking, fixed: Math.round(number) } });
    if (staking.mode === "percent") onChange({ ...ledger, staking: { ...staking, percent: Math.min(number, 50) } });
  };
  const example = staking.mode === "fixed" ? Math.min(staking.fixed, balance)
    : staking.mode === "percent" ? Math.floor((balance * staking.percent) / 100 / STAKING.roundTo) * STAKING.roundTo
    : 0;
  const lossesToHalve = example > 0 ? Math.ceil((balance * 0.5) / example) : 0;
  const risk = lossesToHalve ? losingStreakChance(1 - SAFE_WIN_RATE, lossesToHalve, BETS_PER_MONTH) : 0;
  return (
    <Card className="px-5 py-4">
      <div className="text-sm font-semibold">Stake per slip</div>
      <div className="mt-3">
        <Segmented options={[{ id: "smart", label: "Smart" }, { id: "percent", label: "% of balance" }, { id: "fixed", label: "Fixed TSh" }]}
          value={staking.mode} onChange={(m) => setMode(m as StakingMode)} />
      </div>
      {staking.mode === "smart" ? (
        <p className="mt-3 text-xs text-ink-2">¼ Kelly by value · max {pct(STAKING.maxTier.safe)} of balance on Solid.</p>
      ) : (
        <>
          <label className="mt-3 flex items-center gap-2 rounded-xl bg-surface-2 px-3 py-2.5">
            <span className="text-xs text-ink-3">{staking.mode === "fixed" ? "TSh" : "%"}</span>
            <input inputMode="numeric" aria-label={staking.mode === "fixed" ? "Fixed stake in TSh" : "Percent of balance"}
              className="w-full bg-transparent text-base font-bold outline-none" value={text} onChange={(e) => save(e.target.value)} />
          </label>
          {balance > 0 && example > 0 && (
            <p className={`mt-3 text-xs leading-relaxed ${risk > 0.5 ? "text-critical-ink" : risk > 0.2 ? "text-warning-ink" : "text-ink-2"}`}>
              {tsh(example)} = {pct(example / balance)} of balance · losing half takes {lossesToHalve} Solid slips lost in a row
              · chance in a month <b>{pct(risk)}</b>
            </p>
          )}
        </>
      )}
      <p className="mt-2 text-[11px] text-ink-3">No value = skip · warnings halve the stake.</p>
      {pilotSettled < STAKING.pilotSlips && (
        <p className="mt-2 rounded-xl bg-warning/15 px-3 py-2 text-[11px] text-warning-ink">
          Pilot: max {pct(STAKING.pilotCap)} per slip until {STAKING.pilotSlips} slips settle ({pilotSettled}/{STAKING.pilotSlips}).
        </p>
      )}
    </Card>
  );
}

const signed = (amount: number) => `${amount >= 0 ? "+" : "−"}${tsh(Math.abs(amount))}`;

function AmountForm({ label, onSubmit, onCancel }: { label: string; onSubmit: (amount: number) => void; onCancel: () => void }) {
  const [text, setText] = useState("");
  const amount = Math.round(Number(text.replace(/[^\d.]/g, "")));
  return (
    <form className="mt-3 flex items-center gap-2" onSubmit={(e) => { e.preventDefault(); if (amount > 0) onSubmit(amount); }}>
      <input autoFocus inputMode="numeric" aria-label={label} placeholder={label}
        className="min-w-0 flex-1 rounded-xl bg-surface-2 px-3 py-2.5 text-sm font-bold outline-none ring-accent focus:ring-2"
        value={text} onChange={(e) => setText(e.target.value)} />
      <button type="button" onClick={onCancel} className="rounded-xl px-3 py-2.5 text-sm font-semibold text-ink-3">Cancel</button>
      <button type="submit" disabled={!(amount > 0)} className="btn-primary rounded-xl px-4 py-2.5 text-sm font-semibold disabled:opacity-40">Save</button>
    </form>
  );
}

function AccountCard({ bookmaker, ledger, results, onChange }: {
  bookmaker: Bookmaker; ledger: Ledger; results: Result[]; onChange: (ledger: Ledger) => void;
}) {
  const [mode, setMode] = useState<"start" | "deposit" | "withdrawal" | null>(null);
  const s = summarise(ledger, bookmaker, results);
  const started = ledger.start[bookmaker] > 0 || ledger.entries.some((e) => e.bookmaker === bookmaker);
  const save = (amount: number) => {
    if (mode === "start") onChange({ ...ledger, start: { ...ledger.start, [bookmaker]: amount } });
    else if (mode) onChange({ ...ledger, entries: [...ledger.entries, { id: newId(), type: mode, placedAt: new Date().toISOString(), bookmaker, amount }] });
    setMode(null);
  };
  return (
    <Card className="px-5 py-4">
      <div className="flex items-start justify-between">
        <div>
          <div className="text-[11px] font-medium text-ink-3">{BOOKMAKERS[bookmaker]} balance</div>
          <div className="text-2xl font-extrabold tracking-tight">{started ? tsh(s.balance) : "Not set"}</div>
          {s.pendingStakes > 0 && <div className="text-[11px] text-ink-3">{tsh(s.pendingStakes)} in open bets</div>}
        </div>
        {started && (
          <div className="text-right">
            <div className="text-[11px] text-ink-3">Betting profit</div>
            <div className={`text-base font-bold ${s.profit >= 0 ? "text-good-ink" : "text-critical-ink"}`}>{signed(s.profit)}</div>
          </div>
        )}
      </div>
      {mode ? (
        <AmountForm label={mode === "start" ? "Balance now (TSh)" : mode === "deposit" ? "Deposit (TSh)" : "Withdrawal (TSh)"}
          onSubmit={save} onCancel={() => setMode(null)} />
      ) : (
        <div className="mt-3 flex gap-2">
          {!started ? (
            <button onClick={() => setMode("start")} className="flex-1 btn-primary rounded-xl py-2.5 text-sm font-semibold">Set balance</button>
          ) : (
            <>
              <button onClick={() => setMode("deposit")} className="flex-1 rounded-xl bg-surface-2 py-2.5 text-sm font-semibold">+ Deposit</button>
              <button onClick={() => setMode("withdrawal")} className="flex-1 rounded-xl bg-surface-2 py-2.5 text-sm font-semibold">− Withdraw</button>
              <button onClick={() => setMode("start")} className="rounded-xl bg-surface-2 px-3 py-2.5 text-xs font-semibold text-ink-3" aria-label="Correct starting balance">Fix</button>
            </>
          )}
        </div>
      )}
    </Card>
  );
}

const monthLabel = (month: string) =>
  new Date(`${month}-15T12:00:00`).toLocaleDateString(undefined, { month: "long", year: "numeric" });
const shiftMonth = (month: string, by: number) => {
  const d = new Date(`${month}-15T12:00:00`);
  d.setMonth(d.getMonth() + by);
  return d.toISOString().slice(0, 7);
};

/** A placed bet not yet settled officially: its live state while its matches play. */
function PendingBetStatus({ bet }: { bet: PlacedBet }) {
  const live = useSlipLive(bet.legs, bet.flexi?.minCorrect);
  return live ? <SlipLivePill legs={bet.legs} need={bet.flexi?.minCorrect} /> : <StatusPill status="pending" />;
}

/** One month of placed bets: totals, a strip of days with bets, and the chosen day's bets as a table. */
function PlacedBets({ bets, results, onDelete }: { bets: PlacedBet[]; results: Result[]; onDelete: (id: string) => void }) {
  const sortedDays = bets.map((b) => b.day).sort();
  const latest = sortedDays[sortedDays.length - 1];
  const [month, setMonth] = useState(latest.slice(0, 7));
  const inMonth = bets.filter((b) => b.day.startsWith(month));
  const days = [...new Set(inMonth.map((b) => b.day))].sort();
  const [picked, setPicked] = useState<string | undefined>();
  const day = picked && days.includes(picked) ? picked : days[days.length - 1];
  const [open, setOpen] = useState<string | null>(null);
  const status = (bet: PlacedBet) => betStatus(bet, results).status;

  const settled = inMonth.filter((b) => status(b) !== "pending");
  const staked = inMonth.reduce((a, b) => a + b.stake, 0);
  const returned = inMonth.filter((b) => status(b) === "won").reduce((a, b) => a + payout(b), 0);
  const profit = returned - settled.reduce((a, b) => a + b.stake, 0);
  const pending = inMonth.length - settled.length;
  const markers: Record<string, DateMarker> = Object.fromEntries(days.map((d) => {
    const s = inMonth.filter((b) => b.day === d).map(status);
    const marker: DateMarker = s.includes("pending") ? "pending" : s.every((x) => x === "won") ? "won" : s.every((x) => x === "lost") ? "lost" : "mixed";
    return [d, marker];
  }));
  const changeMonth = (by: number) => { setMonth(shiftMonth(month, by)); setPicked(undefined); setOpen(null); };

  return (
    <div data-placed-bets>
      <Card className="px-5 py-4" data-month-summary>
        <div className="flex items-center justify-between">
          <button aria-label="Previous month" disabled={month <= sortedDays[0].slice(0, 7)} onClick={() => changeMonth(-1)}
            className="rounded-full px-3 py-1 text-lg font-bold text-ink-2 disabled:opacity-30">‹</button>
          <div className="text-sm font-semibold">{monthLabel(month)}</div>
          <button aria-label="Next month" disabled={month >= latest.slice(0, 7)} onClick={() => changeMonth(1)}
            className="rounded-full px-3 py-1 text-lg font-bold text-ink-2 disabled:opacity-30">›</button>
        </div>
        <div className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3">
          <Stat label="Bets placed" value={String(inMonth.length)} sub={pending ? `${pending} pending` : undefined} />
          <Stat label="Staked" value={tsh(staked)} />
          <Stat label="Returned" value={tsh(returned)} />
          <Stat label="Profit (settled)" value={signed(profit)}
            sub={settled.length ? `${settled.filter((b) => status(b) === "won").length} of ${settled.length} won` : "nothing settled"} />
        </div>
      </Card>

      {days.length ? (
        <>
          <div className="mt-3"><DateStrip dates={days} selected={day} onSelect={setPicked} markers={markers} /></div>
          <Card className="mt-3 overflow-hidden" data-day-bets>
            <div className="grid grid-cols-[minmax(0,1fr)_auto_4.75rem] gap-x-3 border-b border-border/60 px-4 py-2 text-[10px] font-semibold uppercase tracking-wide text-ink-3">
              <span>Slip</span><span className="text-right">Stake · odds</span><span className="text-right">Result</span>
            </div>
            {inMonth.filter((b) => b.day === day).map((bet) => {
              const { status: s, legs } = betStatus(bet, results);
              return (
                <div key={bet.id} data-bet-row className="border-t border-border/60 first:border-t-0">
                  <button className="grid w-full grid-cols-[minmax(0,1fr)_auto_4.75rem] items-center gap-x-3 px-4 py-3 text-left"
                    aria-expanded={open === bet.id} onClick={() => setOpen(open === bet.id ? null : bet.id)}>
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-semibold">{tierInfo(bet.tier, bet.day).title}</span>
                      <span className="block truncate text-[11px] text-ink-3">{BOOKMAKERS[bet.bookmaker]}{bet.flexi ? ` · Flexi ${bet.flexi.minCorrect}/${bet.legs.length}` : ""}</span>
                    </span>
                    <span className="text-right">
                      <span data-bet-stake={bet.stake} className="block text-sm font-semibold">{tsh(bet.stake)}</span>
                      <span className="block text-[11px] text-ink-3">@ {odds(bet.odds)}</span>
                    </span>
                    <span className="flex flex-col items-end gap-0.5">
                      {s === "pending" ? <PendingBetStatus bet={bet} /> : <StatusPill status={s} />}
                      <span className="whitespace-nowrap text-[11px] font-semibold text-ink-2">
                        {s === "won" ? `+${tsh(payout(bet))}` : s === "lost" ? "–" : `pays ${tsh(payout(bet))}`}
                      </span>
                    </span>
                  </button>
                  {open === bet.id && (
                    <div className="px-4 pb-3">
                      <ul className="space-y-1">
                        {bet.legs.map((l, i) => (
                          <li key={i} className="flex items-center gap-2 text-xs text-ink-2">
                            <span className={`w-3 font-bold ${legs[i] === true ? "text-good-ink" : legs[i] === false ? "text-critical-ink" : "text-ink-3"}`}>
                              {legs[i] === true ? "✓" : legs[i] === false ? "✕" : "•"}
                            </span>
                            <span className="truncate">{l.label} · {l.home} v {l.away}</span>
                            {legs[i] == null && <LiveLeg home={l.home} away={l.away} market={l.market} />}
                          </li>
                        ))}
                      </ul>
                      <button onClick={() => onDelete(bet.id)} className="mt-2 text-[11px] text-ink-3">Delete (entered by mistake)</button>
                    </div>
                  )}
                </div>
              );
            })}
          </Card>
        </>
      ) : (
        <div className="mt-3"><Empty>No bets placed in {monthLabel(month)}.</Empty></div>
      )}
    </div>
  );
}

/** Deposits and withdrawals, kept apart from bets, newest month first. */
function Transfers({ transfers, onDelete }: { transfers: Transfer[]; onDelete: (id: string) => void }) {
  const [shown, setShown] = useState(false);
  const months = [...new Set(transfers.map((t) => t.placedAt.slice(0, 7)))].sort().reverse();
  const [month, setMonth] = useState(months[0]);
  const list = transfers.filter((t) => t.placedAt.startsWith(month)).slice().reverse();
  return (
    <Card className="mt-3 overflow-hidden" data-transfers>
      <button className="flex w-full items-center justify-between px-5 py-3.5 text-sm font-semibold" aria-expanded={shown} onClick={() => setShown(!shown)}>
        <span>Deposits &amp; withdrawals</span><span className="text-ink-3">{shown ? "▴" : `${transfers.length} ▾`}</span>
      </button>
      {shown && (
        <>
          {months.length > 1 && (
            <div className="px-5 pb-2">
              <Segmented options={months.slice(0, 3).map((m) => ({ id: m, label: monthLabel(m).split(" ")[0] }))} value={month} onChange={setMonth} />
            </div>
          )}
          {list.map((t) => (
            <div key={t.id} data-transfer-row className="flex items-center justify-between border-t border-border/60 px-5 py-3 text-sm">
              <span>{t.type === "deposit" ? "Deposit" : "Withdrawal"} · {BOOKMAKERS[t.bookmaker]}
                <span className="block text-[11px] text-ink-3">{new Date(t.placedAt).toLocaleDateString(undefined, { day: "numeric", month: "short" })}</span>
              </span>
              <span className="flex items-center gap-3">
                <b>{t.type === "deposit" ? "+" : "−"}{tsh(t.amount)}</b>
                <button onClick={() => onDelete(t.id)} className="text-[11px] text-ink-3" aria-label="Delete entry">✕</button>
              </span>
            </div>
          ))}
        </>
      )}
    </Card>
  );
}

/** Turn on phone notifications ("today's bets are final"); the code links this phone to the daily run. */
function NotificationsCard() {
  const [code, setCode] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  useEffect(() => { currentPushCode().then(setCode).catch(() => setCode(null)); }, []);
  const turnOn = async () => {
    setError(null);
    const result = await enablePush().catch((reason) => ({ error: String(reason), code: undefined }));
    if (result.code) setCode(result.code); else setError(result.error ?? "Could not turn on notifications.");
  };
  const copy = async () => {
    if (!code) return;
    await navigator.clipboard.writeText(code).then(() => setCopied(true)).catch(() => setCopied(false));
  };
  return (
    <Card className="px-5 py-4" data-notifications>
      <div className="text-sm font-semibold">Notifications</div>
      {code ? (
        <>
          <p className="mt-1 text-xs leading-relaxed text-ink-2">✓ On for this phone. Copy this code and send it to Claude once.</p>
          <textarea readOnly value={code} aria-label="Notification code" className="mt-2 h-16 w-full resize-none rounded-xl bg-surface-2 px-3 py-2 text-[10px] text-ink-2 outline-none" />
          <button onClick={copy} className="mt-2 w-full btn-primary rounded-xl py-2.5 text-sm font-semibold">{copied ? "Copied ✓" : "Copy code"}</button>
        </>
      ) : (
        <>
          <p className="mt-1 text-xs leading-relaxed text-ink-2">A message when today's slips are final.
            {pushSupported() ? "" : " iPhone: add BetPredz to the Home Screen first."}</p>
          <button onClick={turnOn} className="mt-3 w-full btn-primary rounded-xl py-2.5 text-sm font-semibold">Turn on notifications</button>
        </>
      )}
      {error && <p className="mt-2 text-xs text-critical-ink">{error}</p>}
    </Card>
  );
}

const SIM_TIERS: SimTier[] = ["trial", "safe", "medium", "big"];
const simName = (t: SimTier) => (t === "trial" ? "Trial" : TIERS[t].title);

/** Simulated Betpawa account: every final slip taken at fixed stakes (no real money). */
function SimulatedAccount({ sim }: { sim: Simulation }) {
  const [showAll, setShowAll] = useState(false);
  const slips = sim.slips.slice().reverse();
  const days = [...new Set(slips.map((s) => s.round))];
  const shown = showAll ? days : days.slice(0, 3);
  const fmtDay = (d: string) => new Date(`${d}T12:00:00`).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
  return (
    <Card className="overflow-hidden" data-simulation>
      <div className="px-5 py-4">
        <div className="text-[11px] font-medium text-ink-3">Simulated Betpawa account · not real money</div>
        <div className={`mt-1 text-3xl font-extrabold tracking-tight ${sim.balance < 0 ? "text-critical-ink" : ""}`}>{sim.balance < 0 ? `−${tsh(-sim.balance)}` : tsh(sim.balance)}</div>
        <div className="mt-1 text-xs text-ink-2">
          Started {tsh(sim.start_balance)} on {fmtDay(sim.start)} · profit {signed(sim.profit)}
          {sim.pending_stake > 0 && <> · {tsh(sim.pending_stake)} in play</>}
        </div>
        <div className="mt-1 text-[11px] text-ink-3">
          Every final slip until {fmtDay(sim.end)}: {SIM_TIERS.map((t) => `${simName(t)} ${tsh(sim.stakes[t])}`).join(" · ")} (Big stopped 7 Dec; Safe and Medium became Solid and Value on 23 Dec)
        </div>
      </div>
      {sim.methods && (
        <div data-sim-methods className="grid grid-cols-3 gap-3 border-t border-border/60 px-5 py-3">
          {(["old", "new", "solid_value"] as const).map((k) => {
            const m = sim.methods![k] ?? { slips: 0, won: 0, staked: 0, profit: 0 };
            return (
              <div key={k} className="text-xs">
                <div className="text-[11px] font-medium text-ink-3">{k === "old" ? "Old method" : k === "new" ? "New method (Safe/Medium)" : "Solid / Value"}</div>
                <div className={`mt-0.5 font-bold ${m.profit > 0 ? "text-good-ink" : m.profit < 0 ? "text-critical-ink" : "text-ink-3"}`}>{m.slips ? signed(m.profit) : "No results yet"}</div>
                {m.slips > 0 && <div className="text-ink-2">{m.won}/{m.slips} won · {m.profit >= 0 ? "+" : "−"}{Math.abs(Math.round((m.profit / m.staked) * 100))}% of stakes</div>}
              </div>
            );
          })}
        </div>
      )}
      <ul className="border-t border-border/60">
        {SIM_TIERS.map((t) => {
          const r = sim.tiers[t];
          return (
            <li key={t} data-sim-tier={t} className="flex items-center justify-between gap-3 border-t border-border/60 px-5 py-2.5 text-xs first:border-t-0">
              <span className="font-semibold text-ink">{simName(t)}</span>
              <span className="text-ink-2">{r.slips ? `${r.won}/${r.won + r.lost} won${r.pending ? ` · ${r.pending} pending` : ""} · staked ${tsh(r.staked)}` : "no slips yet"}</span>
              <span className={`shrink-0 font-semibold ${r.profit > 0 ? "text-good-ink" : r.profit < 0 ? "text-critical-ink" : "text-ink-3"}`}>{signed(r.profit)}</span>
            </li>
          );
        })}
      </ul>
      {days.length > 0 && (
        <div className="border-t border-border/60 px-5 py-3">
          {shown.map((d) => (
            <div key={d} className="py-1.5">
              <div className="text-[11px] font-semibold text-ink-3">{fmtDay(d)}</div>
              {slips.filter((s) => s.round === d).map((s) => (
                <div key={s.tier} data-sim-slip className="mt-1 flex items-center justify-between gap-3 text-xs">
                  <span className="text-ink">{simName(s.tier)} · odds {odds(s.odds)}</span>
                  <span className="flex items-center gap-2">
                    <span className="text-ink-3">{tsh(s.stake)}</span>
                    <StatusPill status={s.status} />
                    {s.status === "won" && <span className="font-semibold text-good-ink">+{tsh(s.returned)}</span>}
                  </span>
                </div>
              ))}
            </div>
          ))}
          {days.length > 3 && (
            <button className="mt-1 text-xs font-semibold text-accent" onClick={() => setShowAll(!showAll)}>
              {showAll ? "Show fewer days" : `Show all ${days.length} days`}
            </button>
          )}
        </div>
      )}
    </Card>
  );
}

export function Money({ ledger, results, simulation, onChange }: { ledger: Ledger; results: Result[]; simulation?: Simulation; onChange: (ledger: Ledger) => void }) {
  const accounts = Object.keys(BOOKMAKERS) as Bookmaker[];
  const totals = accounts.map((b) => summarise(ledger, b, results));
  const profit = totals.reduce((a, s) => a + s.profit, 0);
  const staked = totals.reduce((a, s) => a + s.staked, 0);
  const won = totals.reduce((a, s) => a + s.won, 0);
  const lost = totals.reduce((a, s) => a + s.lost, 0);
  const bets = ledger.entries.filter(isBet).slice().reverse();
  const transfers = ledger.entries.filter(isTransfer);
  const month = new Date().toISOString().slice(0, 7);
  const monthProfit = bets.filter((b) => b.placedAt.startsWith(month)).reduce((a, b) => {
    const { status } = betStatus(b, results);
    return status === "pending" ? a : a + (status === "won" ? payout(b) : 0) - b.stake;
  }, 0);
  const remove = (id: string) => onChange({ ...ledger, entries: ledger.entries.filter((e) => e.id !== id) });

  return (
    <div>
      {simulation && (
        <>
          <SectionTitle>Simulation</SectionTitle>
          <SimulatedAccount sim={simulation} />
          <SectionTitle>Your accounts</SectionTitle>
        </>
      )}
      <div className="space-y-3">{accounts.map((b) => <AccountCard key={b} bookmaker={b} ledger={ledger} results={results} onChange={onChange} />)}</div>

      <SectionTitle>Staking</SectionTitle>
      <StakingCard ledger={ledger} balance={totals[0].balance} pilotSettled={settledSlips(ledger, results)} onChange={onChange} />

      <SectionTitle>Overall</SectionTitle>
      <Card className="grid grid-cols-3 gap-3 px-5 py-4">
        <Stat label="Profit" value={signed(profit)} sub={staked ? `ROI ${pct(profit / staked, 1)}` : "no settled bets"} />
        <Stat label="This month" value={signed(monthProfit)} />
        <Stat label="Slips won" value={won + lost ? `${won}/${won + lost}` : "–"} sub={won + lost ? pct(won / (won + lost)) : undefined} />
      </Card>
      <p className="mt-2 px-2 text-xs text-ink-3">Deposits and withdrawals never count as profit.</p>

      <SectionTitle aside={bets.length ? `${bets.length}` : undefined}>Placed bets</SectionTitle>
      {bets.length ? (
        <PlacedBets bets={bets} results={results} onDelete={remove} />
      ) : (
        <Empty>Tap <b>I placed this bet</b> on a slip to track it here.</Empty>
      )}
      {transfers.length > 0 && <Transfers transfers={transfers} onDelete={remove} />}
      <SectionTitle>Notifications</SectionTitle>
      <NotificationsCard />
      <p className="mt-3 px-2 text-xs text-ink-3">Saved on this device only.</p>
    </div>
  );
}
