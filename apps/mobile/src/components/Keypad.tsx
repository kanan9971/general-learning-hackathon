import { useEffect } from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';

import { AnimatedPressable } from '@/components/Motion';
import { Palette, Radius } from '@/constants/theme';

const ROWS = [
  ['7', '8', '9'],
  ['4', '5', '6'],
  ['1', '2', '3'],
  ['−', '0', '.'],
];

/** Applies one key to the text typed so far. The minus key flips the sign, wherever you are in the number. */
export function applyKey(value: string, key: string): string {
  if (key === 'del') return value.slice(0, -1);
  if (key === '−') return value.startsWith('−') ? value.slice(1) : `−${value}`;
  if (key === '.' && value.includes('.')) return value;
  return value.replace(/\D/g, '').length >= 10 && key !== '.' ? value : value + key;
}

export function parseEntry(value: string): number | null {
  const n = Number(value.replace('−', '-'));
  return /\d/.test(value) && Number.isFinite(n) ? n : null;
}

/**
 * Number pad with a minus key (iOS number keyboards have none). Physical keyboards work on web:
 * digits, ".", "-", Backspace and Enter.
 */
export function Keypad({ onKey, onEnter, canEnter }: { onKey: (key: string) => void; onEnter: () => void; canEnter: boolean }) {
  useEffect(() => {
    if (Platform.OS !== 'web') return;
    const down = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if (/^[0-9.]$/.test(e.key)) onKey(e.key);
      else if (e.key === '-') onKey('−');
      else if (e.key === 'Backspace') onKey('del');
      else if (e.key === 'Enter' && !e.repeat) onEnter();
      else return;
      e.preventDefault();
    };
    window.addEventListener('keydown', down);
    return () => window.removeEventListener('keydown', down);
  }, [onKey, onEnter]);

  return (
    <View style={styles.pad}>
      <View style={{ flex: 3, gap: 8 }}>
        {ROWS.map((row) => (
          <View key={row[0]} style={styles.row}>
            {row.map((k) => (
              <Key key={k} label={k} a11y={k === '−' ? 'Minus' : k === '.' ? 'Decimal point' : k} onPress={() => onKey(k)} />
            ))}
          </View>
        ))}
      </View>
      <View style={{ flex: 1, gap: 8 }}>
        <Key label="⌫" a11y="Delete" onPress={() => onKey('del')} />
        <Key label="Next" a11y="Next question" onPress={onEnter} primary disabled={!canEnter} tall />
      </View>
    </View>
  );
}

function Key({ label, a11y, onPress, primary, disabled, tall }: { label: string; a11y: string; onPress: () => void; primary?: boolean; disabled?: boolean; tall?: boolean }) {
  return (
    <AnimatedPressable
      accessibilityRole="button"
      accessibilityLabel={a11y}
      disabled={disabled}
      onPress={onPress}
      haptic="selection"
      pressScale={0.95}
      style={[styles.key, tall && styles.tall, primary && { backgroundColor: disabled ? Palette.surfaceSunken : Palette.primary, borderWidth: 0 }]}
    >
      <Text style={[styles.label, primary && { fontSize: 17, color: disabled ? Palette.subtle : Palette.white }]}>{label}</Text>
    </AnimatedPressable>
  );
}

const KEY_H = 54;
const styles = StyleSheet.create({
  pad: { flexDirection: 'row', gap: 8 },
  row: { flexDirection: 'row', gap: 8 },
  key: {
    flex: 1,
    height: KEY_H,
    flexBasis: 0,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: Radius.sm,
    borderWidth: 1,
    borderColor: Palette.border,
    backgroundColor: Palette.surface,
  },
  tall: { flex: 3, height: undefined },
  label: { fontSize: 22, fontWeight: '600', color: Palette.text, fontVariant: ['tabular-nums'] },
});
