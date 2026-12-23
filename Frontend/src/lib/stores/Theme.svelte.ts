import { Appearance, Theme } from '$lib/enums/Theme';

class ThemeState {
  appearance = $state<Appearance>(Appearance.Light);
  theme = $state<Theme>(Theme.Purple);

  constructor() {
    if (typeof window !== 'undefined' && typeof localStorage !== 'undefined') {
      const savedTheme = localStorage.getItem('theme') as Theme;
      if (savedTheme && Object.values(Theme).includes(savedTheme)) {
        this.theme = savedTheme;
      }
      this.applyTheme(this.theme);

      const savedAppearance = localStorage.getItem('appearance') as Appearance;
      if (savedAppearance && Object.values(Appearance).includes(savedAppearance)) {
        this.appearance = savedAppearance;
      }
      this.applyAppearance(this.appearance);

      // Listen for system appearance preference changes
      const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');
      mediaQuery.addEventListener('change', () => {
        if (this.appearance === Appearance.System) {
          this.applyAppearance(Appearance.System);
        }
      });
    }
  }

  setAppearance(appearance: Appearance) {
    this.appearance = appearance;
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem('appearance', appearance);
    }
    this.applyAppearance(appearance);
  }

  setTheme(theme: Theme) {
    this.theme = theme;
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem('theme', theme);
    }
    this.applyTheme(theme);
  }

  private applyTheme(theme: Theme) {
    if (typeof document !== 'undefined') {
      const daisyTheme = `light-${theme.toLowerCase()}`;
      document.documentElement.setAttribute('data-theme', daisyTheme);
    }
  }

  private applyAppearance(appearance: Appearance) {
    if (typeof document !== 'undefined') {
      let isDark = false;
      if (appearance === Appearance.Dark) {
        isDark = true;
      } else if (appearance === Appearance.System && typeof window !== 'undefined') {
        isDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
      }

      if (isDark) {
        document.documentElement.classList.add('dark');
      } else {
        document.documentElement.classList.remove('dark');
      }
    }
  }
}

export const themeState = new ThemeState();