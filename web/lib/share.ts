/** Hand a link over: the phone's own share sheet, or else the clipboard.
    "blocked" means neither worked, so show the link to copy by hand. */
export async function shareLink(title: string, url: string): Promise<"shared" | "copied" | "blocked"> {
  if (navigator.share) {
    try {
      await navigator.share({ title, url });
      return "shared";
    } catch (problem) {
      if ((problem as Error).name === "AbortError") return "shared";
    }
  }
  try {
    await navigator.clipboard.writeText(url);
    return "copied";
  } catch {
    return "blocked";
  }
}
