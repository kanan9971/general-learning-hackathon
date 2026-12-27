import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';
import { Stack, useRouter } from 'expo-router';

import {
  getPitch,
  getPitchSetup,
  replyToPitch,
  resumePitch,
  startPitch,
  type Pitch,
  type PitchKind,
  type PitchSetup,
  type PitchStructure,
} from '@/api/client';
import { Card } from '@/components/Card';
import { ChipRow } from '@/components/Chip';
import { DataModeBadge } from '@/components/DataModeBadge';
import { Disclaimer } from '@/components/Disclaimer';
import { FormField } from '@/components/FormField';
import { HeadlineItem } from '@/components/HeadlineItem';
import { HeroCard } from '@/components/HeroCard';
import { LabelledSection } from '@/components/LabelledSection';
import { AnimatedPressable } from '@/components/Motion';
import { MoveRow } from '@/components/MoveRow';
import { PrimaryButton } from '@/components/PrimaryButton';
import { ProgressBar } from '@/components/ProgressBar';
import { Screen } from '@/components/Screen';
import { SectionHeader } from '@/components/SectionHeader';
import { SegmentedTabs } from '@/components/SegmentedTabs';
import { SelectableChip } from '@/components/SelectableChip';
import { ThemedText } from '@/components/themed-text';
import { TimedAnswer } from '@/components/TimedAnswer';
import { OnDark, Palette } from '@/constants/theme';
import { asOfLabel } from '@/lib/format';
import { getPlan } from '@/lib/learner';

type Draft = Omit<PitchStructure, 'entry' | 'target' | 'stop'> & { entry: string; target: string; stop: string };
const EMPTY: Draft = {
  kind: 'long', instrument: '', symbol: null, direction: 'up', thesis: '', catalyst: '', priced_in: '',
  entry: '', target: '', stop: '', timeframe: '', risks: '', expression: '',
};
const TEXT_FIELDS: { id: 'thesis' | 'catalyst' | 'priced_in' | 'risks' | 'expression'; label: string; hint: string; min: number }[] = [
  { id: 'thesis', label: 'Thesis', hint: 'What do you believe, and why?', min: 20 },
  { id: 'catalyst', label: 'Catalyst', hint: 'What makes it move inside your timeframe?', min: 10 },
  { id: 'priced_in', label: "What's priced in", hint: 'What does the market already expect, and where do you differ?', min: 10 },
  { id: 'risks', label: 'Top risks', hint: 'What would prove you wrong?', min: 10 },
  { id: 'expression', label: "How you'd express it", hint: 'Shares, options, futures, a spread?', min: 2 },
];
const num = (s: string) => (s.trim() === '' ? NaN : Number(s.replace(/,/g, '').replace('−', '-')));
const message = (e: unknown) => (e instanceof Error ? e.message : 'Something went wrong');

export default function PitchScreen() {
  const [setup, setSetup] = useState<PitchSetup | null>(null);
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const [stage, setStage] = useState<'build' | 'deliver'>('build');
  const [take, setTake] = useState(0);
  const [pitch, setPitch] = useState<Pitch | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setError(null);
    getPitchSetup()
      .then(setSetup)
      .catch((e) => setError(message(e)));
  }, []);
  useEffect(load, [load]);

  const run = async (fn: () => Promise<Pitch>) => {
    setBusy(true);
    setError(null);
    try {
      setPitch(await fn());
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  };

  const reset = () => {
    setPitch(null);
    setDraft(EMPTY);
    setStage('build');
    load();
  };

  if (!setup) {
    return (
      <Screen safeEdges={['bottom']}>
        {error ? (
          <Card tone="error">
            <ThemedText type="small">{error}</ThemedText>
            <PrimaryButton label="Try again" variant="secondary" onPress={load} />
          </Card>
        ) : (
          <ActivityIndicator color={Palette.primary} />
        )}
      </Screen>
    );
  }
  if (pitch?.scorecard) return <Scorecard pitch={pitch} onAgain={reset} />;
  if (pitch) return <Interview pitch={pitch} seconds={setup.reply_seconds} busy={busy} error={error} run={run} />;

  if (stage === 'deliver') {
    const structure = { ...draft, entry: num(draft.entry), target: num(draft.target), stop: num(draft.stop) };
    return (
      <Screen title="Make your pitch" subtitle="View, catalyst, what's priced in, levels, risks. Your notes stay below." safeEdges={['bottom']} resetKey="deliver">
        <Stack.Screen options={{ title: 'Your pitch' }} />
        <TimedAnswer
          key={take}
          seconds={setup.seconds}
          minChars={40}
          placeholder="I want to be long…"
          cta={busy ? 'The interviewer is thinking…' : 'Finish my pitch'}
          busy={busy}
          onSubmit={(text) => void run(async () => startPitch({ structure, pitch: text, level: (await getPlan())?.level }))}
          onRestart={() => setTake((n) => n + 1)}
        />
        <ErrorText text={error} />
        <Notes s={structure} />
        <PrimaryButton label="Edit my trade" variant="ghost" onPress={() => setStage('build')} />
      </Screen>
    );
  }

  return (
    <Build
      setup={setup}
      draft={draft}
      setDraft={setDraft}
      onReady={() => {
        setTake((n) => n + 1);
        setError(null);
        setStage('deliver');
      }}
      onOpen={(id) => void run(() => getPitch(id))}
      error={error}
    />
  );
}

function ErrorText({ text }: { text: string | null }) {
  return text ? (
    <ThemedText type="small" style={{ color: Palette.error }} accessibilityRole="alert">
      {text}
    </ThemedText>
  ) : null;
}

// ---- 1 · Build the trade (no clock) ----
function Build({ setup, draft, setDraft, onReady, onOpen, error }: { setup: PitchSetup; draft: Draft; setDraft: (d: Draft) => void; onReady: () => void; onOpen: (id: string) => void; error: string | null }) {
  const set = (patch: Partial<Draft>) => setDraft({ ...draft, ...patch });
  const setKind = (kind: PitchKind) => set({ kind, direction: kind === 'short' ? 'down' : kind === 'long' ? 'up' : draft.direction });
  const chosen = setup.instruments.find((m) => m.symbol === draft.symbol);
  const [entry, target, stop] = [num(draft.entry), num(draft.target), num(draft.stop)];
  const up = draft.direction === 'up';
  const filled = [entry, target, stop].every(Number.isFinite);
  const problem = !filled
    ? null
    : (up ? target <= entry : target >= entry)
      ? `For the level to go ${draft.direction}, the target must be ${up ? 'above' : 'below'} your entry.`
      : (up ? stop >= entry : stop <= entry)
        ? `For the level to go ${draft.direction}, the stop must be ${up ? 'below' : 'above'} your entry.`
        : null;
  const ready = filled && !problem && draft.instrument.trim().length > 1 && draft.timeframe.trim().length > 1 && TEXT_FIELDS.every((f) => draft[f.id].trim().length >= f.min);

  return (
    <Screen
      title="Pitch me a trade"
      subtitle="Build your idea, pitch it in 90 seconds, then defend it against three questions."
      safeEdges={['bottom']}
      footer={
        <>
          <PrimaryButton label="Start the 90-second clock" icon="mic-outline" disabled={!ready} onPress={onReady} />
          <Disclaimer />
        </>
      }
    >
      <Stack.Screen options={{ title: 'Pitch a trade' }} />
      <SegmentedTabs
        tabs={[
          { id: 'long' as PitchKind, label: 'Long' },
          { id: 'short' as PitchKind, label: 'Short' },
          { id: 'macro' as PitchKind, label: 'Macro' },
        ]}
        value={draft.kind}
        onChange={setKind}
      />
      <DataModeBadge mode={setup.data_mode} asOf={asOfLabel(setup.as_of)} />
      <SectionHeader title="What are you trading?" />
      <ChipRow>
        {setup.instruments.map((m) => (
          <SelectableChip
            key={m.symbol}
            label={m.label}
            selected={draft.symbol === m.symbol}
            onPress={() => set(draft.symbol === m.symbol ? { symbol: null, instrument: '' } : { symbol: m.symbol, instrument: m.label, entry: String(m.level) })}
          />
        ))}
      </ChipRow>
      {chosen ? (
        <LabelledSection kind="fact" title="Where it is now">
          <MoveRow move={chosen} showFiveDay />
        </LabelledSection>
      ) : (
        <FormField label="Or type something else" value={draft.instrument} onChangeText={(v) => set({ instrument: v, symbol: null })} maxLength={80} />
      )}

      <LabelledSection kind="you" title="Your trade">
        <View style={{ gap: 16 }}>
          <View style={{ gap: 6 }}>
            <ThemedText type="smallBold">Which way must the quoted level go?</ThemedText>
            <ChipRow>
              <SelectableChip label="Up" selected={up} onPress={() => set({ direction: 'up' })} />
              <SelectableChip label="Down" selected={!up} onPress={() => set({ direction: 'down' })} />
            </ChipRow>
            <ThemedText type="caption" themeColor="textSecondary">
              Quoting a yield? Being long the bond means the yield must go down.
            </ThemedText>
          </View>
          <View style={styles.levels}>
            {(['entry', 'target', 'stop'] as const).map((k) => (
              <View key={k} style={{ flex: 1 }}>
                <FormField
                  label={k[0].toUpperCase() + k.slice(1)}
                  value={draft[k]}
                  onChangeText={(v) => set({ [k]: v })}
                  keyboardType="numbers-and-punctuation"
                  inputMode="decimal"
                />
              </View>
            ))}
          </View>
          <ErrorText text={problem} />
          <FormField label="Timeframe" hint="For example: 4 weeks" value={draft.timeframe} onChangeText={(v) => set({ timeframe: v })} maxLength={60} />
          {TEXT_FIELDS.map((f) => (
            <FormField
              key={f.id}
              label={f.label}
              hint={f.hint}
              value={draft[f.id]}
              onChangeText={(v) => set({ [f.id]: v })}
              multiline
              maxLength={300}
              style={{ height: 76, paddingTop: 10 }}
            />
          ))}
        </View>
      </LabelledSection>
      {!ready ? (
        <ThemedText type="caption" themeColor="textSecondary">
          Fill in every part to start the clock. A phrase is enough.
        </ThemedText>
      ) : null}

      {setup.headlines.length ? (
        <>
          <SectionHeader title="In the news" />
          <Card style={{ paddingVertical: 4, gap: 0 }}>
            {setup.headlines.map((h, i) => (
              <HeadlineItem key={h.id} item={h} compact divider={i > 0} />
            ))}
          </Card>
        </>
      ) : null}
      {setup.recent.length ? (
        <>
          <SectionHeader title="Your pitches" />
          <Card style={{ gap: 4 }}>
            {setup.recent.map((r) => (
              <AnimatedPressable key={r.id} accessibilityRole="button" onPress={() => onOpen(r.id)} style={styles.recent}>
                <ThemedText type="small">
                  {r.kind === 'macro' ? 'Macro' : r.kind === 'long' ? 'Long' : 'Short'} · {r.instrument}
                </ThemedText>
                <ThemedText type="smallBold">{r.score ?? 'Unfinished'}</ThemedText>
              </AnimatedPressable>
            ))}
          </Card>
          <ErrorText text={error} />
        </>
      ) : null}
    </Screen>
  );
}

function Notes({ s }: { s: PitchStructure }) {
  return (
    <LabelledSection kind="you" title={`${s.instrument} · ${s.timeframe}`}>
      <ThemedText type="small">
        Entry {s.entry} · target {s.target} · stop {s.stop}
      </ThemedText>
      {TEXT_FIELDS.map((f) => (
        <ThemedText key={f.id} type="small">
          <ThemedText type="smallBold">{f.label}: </ThemedText>
          {s[f.id]}
        </ThemedText>
      ))}
    </LabelledSection>
  );
}

// ---- 2 · Three pushbacks, one at a time, no feedback yet ----
function Interview({ pitch, seconds, busy, error, run }: { pitch: Pitch; seconds: number; busy: boolean; error: string | null; run: (fn: () => Promise<Pitch>) => Promise<void> }) {
  const turn = pitch.turns.length - 1;
  const open = pitch.status === 'questioning' && turn >= 0 && !pitch.turns[turn].reply;
  if (!open) {
    return (
      <Screen safeEdges={['bottom']} title={pitch.status === 'awaiting_score' ? 'All three answered' : 'Pick up where you left off'}>
        <Stack.Screen options={{ title: 'Interview' }} />
        <Card>
          <ThemedText type="small">Your answers are saved. The AI interviewer didn&apos;t respond, so {pitch.status === 'awaiting_score' ? 'there is no score yet.' : 'the next question is missing.'}</ThemedText>
          <PrimaryButton label={pitch.status === 'awaiting_score' ? 'Get my scorecard' : 'Continue'} loading={busy} disabled={busy} onPress={() => void run(() => resumePitch(pitch.id))} />
        </Card>
        <ErrorText text={error} />
      </Screen>
    );
  }
  const last = turn === pitch.total_turns - 1;
  return (
    <Screen safeEdges={['bottom']} resetKey={String(turn)}>
      <Stack.Screen options={{ title: `Question ${turn + 1} of ${pitch.total_turns}` }} />
      <HeroCard>
        <ThemedText type="kicker" style={{ color: OnDark.accent }}>
          Interviewer
        </ThemedText>
        <Text style={styles.question}>{pitch.turns[turn].question}</Text>
      </HeroCard>
      <TimedAnswer
        key={turn}
        seconds={seconds}
        minChars={10}
        placeholder="Answer the question first, then explain"
        cta={busy ? (last ? 'Scoring your interview…' : 'The interviewer is thinking…') : 'Answer'}
        busy={busy}
        onSubmit={(reply) => void run(() => replyToPitch(pitch.id, { turn, reply }))}
      />
      <ErrorText text={error} />
      <Notes s={pitch.structure} />
    </Screen>
  );
}

// ---- 3 · Scorecard ----
function Scorecard({ pitch, onAgain }: { pitch: Pitch; onAgain: () => void }) {
  const router = useRouter();
  const c = pitch.scorecard!;
  return (
    <Screen
      safeEdges={['bottom']}
      resetKey="score"
      footer={
        <>
          <PrimaryButton label="Pitch another trade" icon="refresh" onPress={onAgain} />
          <PrimaryButton label="Back to today" variant="ghost" onPress={() => router.dismissTo('/(tabs)')} />
        </>
      }
    >
      <Stack.Screen options={{ title: 'Scorecard' }} />
      <HeroCard tone={c.score >= 70 ? 'success' : 'primary'}>
        <ThemedText type="kicker" style={{ color: OnDark.accent }}>
          {pitch.structure.instrument}
        </ThemedText>
        <ThemedText type="display" style={{ color: OnDark.fg }}>
          {c.score}/100
        </ThemedText>
        <ThemedText type="small" style={{ color: OnDark.muted }}>
          {pitch.check.reward_to_risk !== null ? `Your levels make ${pitch.check.reward_to_risk} for every 1 risked. ` : ''}
          This scores your reasoning, not whether the trade is a good one.
        </ThemedText>
      </HeroCard>
      <LabelledSection kind="interpretation" title="How it landed">
        <View style={{ gap: 14 }}>
          {c.criteria.map((x) => (
            <View key={x.id} style={{ gap: 4 }}>
              <View style={styles.between}>
                <ThemedText type="smallBold">{x.title}</ThemedText>
                <ThemedText type="smallBold">{x.score}/4</ThemedText>
              </View>
              <ProgressBar percent={(x.score / 4) * 100} color={x.score >= 3 ? Palette.success : x.score === 2 ? Palette.warning : Palette.error} />
              <ThemedText type="small" themeColor="textSecondary">
                {x.comment}
              </ThemedText>
            </View>
          ))}
        </View>
      </LabelledSection>
      <Bullets title="What worked" items={c.strengths} tone="success" />
      <Bullets title="Fix first" items={c.gaps} tone="accent" />
      <LabelledSection kind="teaching" title="Practise next">
        <ThemedText type="small">{c.drill_next}</ThemedText>
      </LabelledSection>
      <SectionHeader title="The interview" />
      <Card>
        <ThemedText type="small">{pitch.pitch}</ThemedText>
      </Card>
      {pitch.turns.map((t, i) => (
        <Card key={i} style={{ gap: 8 }}>
          <ThemedText type="smallBold">{t.question}</ThemedText>
          <ThemedText type="small" themeColor="textSecondary">
            {t.reply}
          </ThemedText>
        </Card>
      ))}
    </Screen>
  );
}

function Bullets({ title, items, tone }: { title: string; items: string[]; tone: 'success' | 'accent' }) {
  if (!items.length) return null;
  return (
    <Card tone={tone}>
      <ThemedText type="smallBold">{title}</ThemedText>
      {items.map((x) => (
        <ThemedText key={x} type="small">
          • {x}
        </ThemedText>
      ))}
    </Card>
  );
}

const styles = StyleSheet.create({
  between: { flexDirection: 'row', justifyContent: 'space-between', gap: 8 },
  levels: { flexDirection: 'row', gap: 10 },
  recent: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', minHeight: 44, gap: 8 },
  question: { color: OnDark.fg, fontSize: 20, lineHeight: 28, fontWeight: '600' },
});
