import { create } from 'zustand'
import type { Branding } from '../types'

interface BrandingState {
  branding: Branding
  setBranding: (b: Branding) => void
  resetBranding: () => void
}

export const DEFAULT_BRANDING: Branding = {
  empresa_nombre: 'Netthplus',
  empresa_logo_url: 'https://www.netthplus.com/wp-content/uploads/2024/03/np-lg.png',
  empresa_color_primary: '#f59f1a',
  empresa_color_secondary: '#57b2e8',
}

const withAlpha = (hex: string, alpha: string) => {
  if (/^#[0-9a-fA-F]{6}$/.test(hex)) return `${hex}${alpha}`
  if (/^#[0-9a-fA-F]{3}$/.test(hex)) {
    const [, r, g, bl] = hex
    return `#${r}${r}${g}${g}${bl}${bl}${alpha}`
  }
  return hex
}

const aplicarBranding = (b: Branding) => {
  document.documentElement.style.setProperty('--brand-50', withAlpha(b.empresa_color_primary, '12'))
  document.documentElement.style.setProperty('--brand-100', withAlpha(b.empresa_color_primary, '22'))
  document.documentElement.style.setProperty('--brand-500', b.empresa_color_primary)
  document.documentElement.style.setProperty('--brand-600', b.empresa_color_primary)
  document.documentElement.style.setProperty('--brand-700', b.empresa_color_secondary)
  document.documentElement.style.setProperty('--brand-900', b.empresa_color_secondary)
  document.title = `${b.empresa_nombre} — SECOP Intelligence`
}

export const useBrandingStore = create<BrandingState>((set) => ({
  branding: DEFAULT_BRANDING,
  setBranding: (b) => {
    set({ branding: b })
    aplicarBranding(b)
  },
  resetBranding: () => {
    set({ branding: DEFAULT_BRANDING })
    aplicarBranding(DEFAULT_BRANDING)
  },
}))
