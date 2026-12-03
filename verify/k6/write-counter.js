// Load that runs for the whole duration of a migration wave (ADR-0003, definition of done #4-#5).
//
//   writes: constant arrival rate of POST /api/write with one run_id and a gap-free seq
//           (0, 1, 2, ... across all VUs). Every acknowledged write (HTTP 201) is logged as
//           "ACK <seq>", so verify/lost-writes.sh can later prove each one is in the database.
//   reads:  constant arrival rate, alternating GET / (nginx) and GET /healthz (app + database).
//
// No retries: a request either succeeds or is counted as failed. Client-side failures are
// informational; the ALB's own CloudWatch metrics (verify/alb-metrics.sh) are the source of truth.
// Run it through verify/run-load.sh, which sets the environment and collects the output.
import http from 'k6/http';
import exec from 'k6/execution';
import { check } from 'k6';
import { Counter } from 'k6/metrics';

const BASE_URL = (__ENV.BASE_URL || '').replace(/\/$/, '');
const RUN_ID = __ENV.RUN_ID;
if (!BASE_URL || !RUN_ID) {
  throw new Error('BASE_URL and RUN_ID are required (use verify/run-load.sh)');
}
const DURATION = __ENV.DURATION || '10m';
const WRITE_RATE = Number(__ENV.WRITE_RATE || 10);
const READ_RATE = Number(__ENV.READ_RATE || 4);

const writesAcked = new Counter('writes_acked');
const writesFailed = new Counter('writes_failed');

export const options = {
  scenarios: {
    writes: {
      executor: 'constant-arrival-rate',
      exec: 'write',
      rate: WRITE_RATE,
      timeUnit: '1s',
      duration: DURATION,
      preAllocatedVUs: 20,
      maxVUs: 200,
    },
    reads: {
      executor: 'constant-arrival-rate',
      exec: 'read',
      rate: READ_RATE,
      timeUnit: '1s',
      duration: DURATION,
      preAllocatedVUs: 5,
      maxVUs: 50,
    },
  },
  // Informational: crossing them makes k6 exit non-zero, but run-load.sh records that and
  // carries on, because the decision is made on server-side metrics and the lost-writes check.
  thresholds: {
    writes_failed: ['count==0'],
    http_req_failed: ['rate==0'],
  },
  tags: { run_id: RUN_ID },
};

const writeParams = {
  headers: { 'Content-Type': 'application/json' },
  timeout: '10s',
  tags: { name: 'POST /api/write' },
};

export function write() {
  const seq = exec.scenario.iterationInTest;
  const res = http.post(`${BASE_URL}/api/write`, JSON.stringify({ run_id: RUN_ID, seq }), writeParams);
  const acked = res.status === 201;
  check(res, { 'write acknowledged (201)': () => acked });
  if (acked) {
    writesAcked.add(1);
    console.log(`ACK ${seq}`);
  } else {
    writesFailed.add(1);
    console.warn(`FAIL ${seq} status=${res.status} error_code=${res.error_code}`);
  }
}

export function read() {
  const healthz = exec.scenario.iterationInTest % 2 === 1;
  const res = http.get(healthz ? `${BASE_URL}/healthz` : `${BASE_URL}/`, {
    timeout: '10s',
    tags: { name: healthz ? 'GET /healthz' : 'GET /' },
  });
  check(res, { 'read ok (200)': (r) => r.status === 200 });
}
