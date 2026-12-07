import assert from 'node:assert/strict';
import { records, phaseNote, phaseOf } from '../src/lib/events.ts';

const PHASE_LABEL = { ongoing: '进行中', past: '已结束', upcoming: '即将开始' };

for (const event of records) {
  const label = PHASE_LABEL[phaseOf(event)];
  const note = phaseNote(event);
  assert.ok(
    note.startsWith(label + ' · '),
    `${event.id}: "${note}" 应以 "${label} · " 开头`,
  );
  assert.equal(
    note.split(label).length - 1,
    1,
    `${event.id}: "${note}" 重复出现阶段名 "${label}"`,
  );
}

console.log(`phaseNote regression OK: ${records.length} records, one phase label each`);
