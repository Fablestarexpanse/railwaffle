import type { Locator, Page } from "@playwright/test";

export class Human {
  clicks = 0; keystrokes = 0; started = Date.now();
  constructor(private page: Page) {}
  /** Reaction + Fitts-style movement time: 300 ms + 100 ms·log2(distance/width + 1), approximated by element size. */
  private async move(target: Locator) {
    const box = await target.boundingBox();
    const w = Math.max(8, box?.width ?? 20);
    await this.page.waitForTimeout(300 + 100 * Math.log2(400 / w + 1));
  }
  async click(target: Locator) { await this.move(target); await target.click(); this.clicks++; }
  async type(target: Locator, text: string) { await this.click(target); await target.fill(""); await target.pressSequentially(text, { delay: 90 }); this.keystrokes += text.length; }
  async select(target: Locator, option: { label: string } | { value: string }) {
    await this.click(target);
    await target.selectOption(option);
  }
  async read(chars: number) { await this.page.waitForTimeout(Math.min(4000, chars * 15)); } // ~250 wpm
  report(name: string) { return { workflow: name, seconds: (Date.now() - this.started) / 1000, clicks: this.clicks, keystrokes: this.keystrokes }; }
}
