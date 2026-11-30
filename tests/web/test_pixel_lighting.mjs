import test from 'node:test';
import assert from 'node:assert/strict';
import { reachesTile } from '../../pixel_web/lamp-light.js';

test('a closed wall blocks the beam and an open threshold admits it', () => {
  const grid = ['.....', '..#..', '..+..', '..#..', '.....'];
  assert.equal(reachesTile(grid, 0, 1, 4, 1), false);
  assert.equal(reachesTile(grid, 0, 2, 4, 2), true);
});

test('light cannot cross the seam between two touching wall corners', () => {
  const sealed = ['..#', '.#.', '...'];
  assert.equal(reachesTile(sealed, 1, 0, 2, 1), false);
  assert.equal(reachesTile(['...', '.#.', '...'], 1, 0, 2, 1), true);
});
