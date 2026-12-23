import type { ColorPaletteId } from '../types/app';

export interface PaletteOption {
  id: ColorPaletteId;
  label: string;
  lightAccent: string;
  darkAccent: string;
  lightCanvas: string;
  darkCanvas: string;
}

export const COLOR_PALETTES: PaletteOption[] = [
  {
    id: 'signal',
    label: 'Signal',
    lightAccent: '#FF5A1F',
    darkAccent: '#FF6229',
    lightCanvas: '#F8F9FB',
    darkCanvas: '#0D1016',
  },
  {
    id: 'cobalt',
    label: 'Cobalt',
    lightAccent: '#2563EB',
    darkAccent: '#3B82F6',
    lightCanvas: '#F5F8FC',
    darkCanvas: '#0B1120',
  },
  {
    id: 'emerald',
    label: 'Emerald',
    lightAccent: '#059669',
    darkAccent: '#10B981',
    lightCanvas: '#F4F9F7',
    darkCanvas: '#0A1411',
  },
  {
    id: 'violet',
    label: 'Violet',
    lightAccent: '#7C3AED',
    darkAccent: '#8B5CF6',
    lightCanvas: '#F8F6FC',
    darkCanvas: '#110D1B',
  },
  {
    id: 'rose',
    label: 'Rose',
    lightAccent: '#E11D48',
    darkAccent: '#F43F5E',
    lightCanvas: '#FBF6F7',
    darkCanvas: '#170C10',
  },
  {
    id: 'teal',
    label: 'Teal',
    lightAccent: '#0D9488',
    darkAccent: '#14B8A6',
    lightCanvas: '#F3F9F9',
    darkCanvas: '#091314',
  },
];

export function getPaletteById(id: string | undefined): PaletteOption {
  return COLOR_PALETTES.find((p) => p.id === id) ?? COLOR_PALETTES[0];
}
