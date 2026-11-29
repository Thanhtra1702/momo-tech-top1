import { describe, expect, it } from "vitest";
import { initialNoticeState, onUserSend } from "./chatState";

// Seeded PRNG (mulberry32) for a deterministic randomized property loop.
function rng(seed: number) {
  let a = seed;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

describe("Property 8: external-service notice shown on send", () => {
  /** **Validates: Requirements 5.4** */
  it("externalServiceNoticeShown is true after any text/image send sequence", () => {
    const rand = rng(20240508);
    for (let i = 0; i < 200; i++) {
      let state = initialNoticeState();
      expect(state.externalServiceNoticeShown).toBe(false);
      const sends = 1 + Math.floor(rand() * 5);
      for (let j = 0; j < sends; j++) {
        const len = Math.floor(rand() * 40);
        let text = "";
        for (let k = 0; k < len; k++) text += String.fromCharCode(32 + Math.floor(rand() * 2000));
        state = onUserSend(state, { text, hasImage: rand() < 0.5 });
        expect(state.externalServiceNoticeShown).toBe(true);
      }
    }
  });
});
