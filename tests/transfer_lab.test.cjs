const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const test = require('node:test');

// Exercise the same offline engine delivered to the browser.
const html = fs.readFileSync(path.join(__dirname, '..', 'assets', 'five_line_transfer_lab.html'), 'utf8');
const script = html.split('<script id="cta-lab-engine">')[1].split('</script>')[0];
const engine = vm.runInNewContext(script.split('(() => {')[0] + '\ncreateCtaRailLab()');

test('one delayed Blue train costs P01 two connections and sixteen minutes', () => {
  const { before, after, delta } = engine.compare('B', 2).rows[0];
  assert.equal(before.end, 46);
  assert.equal(after.end, 62);
  assert.equal(delta, 16);
  assert.equal(before.legs[1].dep, 22);
  assert.equal(after.legs[1].dep, 33);
  assert.equal(before.legs[2].dep, 38);
  assert.equal(after.legs[2].dep, 54);
});

test('each perturbation changes only its train and preserves boarding and transfer constraints', () => {
  for (const line of Object.keys(engine.routes)) {
    for (const offset of [-2, 0, 2]) {
      const run = engine.compare(line, offset);
      assert.equal(run.rows.length, 31);
      const modified = run.after.filter((train, index) => train.start !== run.before[index].start);
      assert.equal(modified.length, offset === 0 ? 0 : 1);
      for (const train of modified) {
        assert.equal(train.line, line);
        assert.equal(train.start, engine.routes[line].target + offset);
      }
      for (const row of run.rows) {
        if (offset === 0) assert.equal(row.delta, 0);
        assert.equal(row.delta, row.after.wait - row.before.wait);
        for (const itinerary of [row.before, row.after]) {
          assert.ok(itinerary.end !== null && itinerary.end <= 100);
          itinerary.legs.forEach((leg, index) => {
            assert.ok(leg.dep >= leg.ready);
            if (index) assert.equal(leg.ready, itinerary.legs[index - 1].arr + 2);
          });
        }
      }
    }
  }
});

test('boarding exactly at departure is possible, and an exhausted timetable leaves an open journey', () => {
  const person = engine.riders[0];
  const trains = engine.service('B', 0);
  const exact = engine.journey({ ...person, ready: 10 }, trains);
  assert.equal(exact.legs[0].dep, 10);
  assert.equal(engine.journey({ ...person, ready: 101 }, trains).end, null);
});
