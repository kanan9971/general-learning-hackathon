import AsyncStorage from '@react-native-async-storage/async-storage';

import { updateProfile, type MarketSectionId } from '@/api/client';

/** What the learner follows in the Markets tab. Saved to the account and cached here. */
export type MarketInterests = {
  sections: MarketSectionId[];
  watch: string[]; // tickers for company analysis
};

const KEY = 'deskready.marketInterests';
export const DEFAULT_INTERESTS: MarketInterests = { sections: ['macro', 'rates', 'companies'], watch: [] };

export async function getInterests(): Promise<MarketInterests> {
  try {
    const raw = await AsyncStorage.getItem(KEY);
    if (!raw) return DEFAULT_INTERESTS;
    const v = JSON.parse(raw) as Partial<MarketInterests>;
    return { sections: v.sections ?? DEFAULT_INTERESTS.sections, watch: v.watch ?? [] };
  } catch {
    return DEFAULT_INTERESTS;
  }
}

export async function saveInterests(v: MarketInterests): Promise<void> {
  await updateProfile({ interests: v });
  await cacheInterests(v);
}

export const clearInterests = () => AsyncStorage.removeItem(KEY);

export async function cacheInterests(v: MarketInterests): Promise<void> {
  await AsyncStorage.setItem(KEY, JSON.stringify(v));
}
