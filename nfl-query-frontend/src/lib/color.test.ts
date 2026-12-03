import { describe, expect, it } from 'vitest';

import { contrastRatio, visibleColor } from './color';

describe('visibleColor', () => {
  it('keeps the primary color when it stands out', () => {
    expect(visibleColor('#AA0000', '#B3995D', '#ffffff')).toBe('#AA0000');
  });

  it('switches to the secondary color when the primary disappears into the background', () => {
    expect(visibleColor('#000000', '#A5ACAF', '#111a2b')).toBe('#A5ACAF');
  });

  it('computes the WCAG ratio', () => {
    expect(contrastRatio('#000000', '#ffffff')).toBeCloseTo(21, 0);
  });
});
