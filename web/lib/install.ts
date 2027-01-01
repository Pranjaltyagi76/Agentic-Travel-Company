import { createStore } from "./store";

/** Chrome's and Edge's offer to install, kept until someone wants it. */
type InstallPrompt = Event & { prompt: () => Promise<unknown> };

export const installPrompt = createStore<InstallPrompt | undefined>(undefined);

/** Listen from every page: browsers make the offer once, soon after loading. */
export function watchInstall() {
  const offer = (event: Event) => {
    event.preventDefault(); // We have our own button.
    installPrompt.set(event as InstallPrompt);
  };
  const done = () => installPrompt.set(undefined);
  window.addEventListener("beforeinstallprompt", offer);
  window.addEventListener("appinstalled", done);
  return () => {
    window.removeEventListener("beforeinstallprompt", offer);
    window.removeEventListener("appinstalled", done);
  };
}

export const isInstalled = () =>
  !!window.matchMedia?.("(display-mode: standalone)").matches || "standalone" in navigator && !!navigator.standalone;

/** iPhones and iPads have no install button, only a menu item. */
export const isApplePhone = () =>
  /iPhone|iPad|iPod/.test(navigator.userAgent) || (/Mac/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
