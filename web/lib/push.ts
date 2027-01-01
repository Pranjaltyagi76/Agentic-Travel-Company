import { getPushKey } from "./api";

export const canPush = () =>
  "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;

const worker = () => navigator.serviceWorker.getRegistration();

/** This browser's own subscription, if it has one and may still use it. */
export async function currentPush() {
  if (!canPush() || Notification.permission !== "granted") return null;
  return (await (await worker())?.pushManager.getSubscription()) ?? null;
}

/** Ask for permission and subscribe. Null if the person said no. */
export async function startPush() {
  // First, as browsers only allow asking right after a click.
  if ((await Notification.requestPermission()) !== "granted") return null;
  const { pushManager } = await navigator.serviceWorker.ready;
  return (await pushManager.getSubscription())
    ?? pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: (await getPushKey()).key });
}

/** Signing out: the next person here shouldn't get these reminders. */
export const stopPush = async () => void (await (await currentPush())?.unsubscribe());
