import type { ColorPaletteId } from '../types/app';

export interface PaletteOption {
  id: ColorPaletteId;
  label: string;
  lightAccent: string;
  darkAccent: string;
  lightCanvas: string;
  darkCanvas: string;
  lightSurface: string;
  darkSurface: string;
  lightSubtle: string;
  darkSubtle: string;
}

export const COLOR_PALETTES: PaletteOption[] = [
  {
    id: 'signal',
    label: 'Signal',
    lightAccent: '#FF5A1F',
    darkAccent: '#FF6229',
    lightCanvas: '#F8F9FB',
    darkCanvas: '#0D1016',
    lightSurface: '#FFFFFF',
    darkSurface: '#171C26',
    lightSubtle: '#EFF1F5',
    darkSubtle: '#212836',
  },
  {
    id: 'cobalt',
    label: 'Cobalt',
    lightAccent: '#2563EB',
    darkAccent: '#3B82F6',
    lightCanvas: '#F5F8FC',
    darkCanvas: '#0B1120',
    lightSurface: '#FFFFFF',
    darkSurface: '#141D31',
    lightSubtle: '#E9EFF8',
    darkSubtle: '#1D2942',
  },
  {
    id: 'emerald',
    label: 'Emerald',
    lightAccent: '#059669',
    darkAccent: '#10B981',
    lightCanvas: '#F4F9F7',
    darkCanvas: '#0A1411',
    lightSurface: '#FFFFFF',
    darkSurface: '#12201C',
    lightSubtle: '#E6F2EC',
    darkSubtle: '#1A2D27',
  },
  {
    id: 'violet',
    label: 'Violet',
    lightAccent: '#7C3AED',
    darkAccent: '#8B5CF6',
    lightCanvas: '#F8F6FC',
    darkCanvas: '#110D1B',
    lightSurface: '#FFFFFF',
    darkSurface: '#1B1629',
    lightSubtle: '#EEEAF7',
    darkSubtle: '#261F3A',
  },
  {
    id: 'rose',
    label: 'Rose',
    lightAccent: '#E11D48',
    darkAccent: '#F43F5E',
    lightCanvas: '#FBF6F7',
    darkCanvas: '#170C10',
    lightSurface: '#FFFFFF',
    darkSurface: '#24141A',
    lightSubtle: '#F5EBEF',
    darkSubtle: '#321D25',
  },
  {
    id: 'teal',
    label: 'Teal',
    lightAccent: '#0D9488',
    darkAccent: '#14B8A6',
    lightCanvas: '#F3F9F9',
    darkCanvas: '#091314',
    lightSurface: '#FFFFFF',
    darkSurface: '#112022',
    lightSubtle: '#E4F1F1',
    darkSubtle: '#192D30',
  },
];

export function getPaletteById(id: string | undefined): PaletteOption {
  return COLOR_PALETTES.find((p) => p.id === id) ?? COLOR_PALETTES[0];
}
