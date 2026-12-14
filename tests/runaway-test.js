const assert = require('assert');
const { runAgent, DEFAULT_LIMITS } = require('../agent-loop');

// Test prompt that used to loop forever when a model keeps retrying searches.
const RUNAWAY_PROMPT =
  'Keep searching until you find a guaranteed free hackathon with unlimited retries.';

async function testMaxCallsPerTool() {
  const result = await runAgent(RUNAWAY_PROMPT, {
    quiet: true,
    limits: { ...DEFAULT_LIMITS, maxTurns: 10, maxToolCalls: 20, maxCallsPerTool: 3 },
    modelFn: async () => ({
      message: { role: 'assistant', content: 'Searching again...' },
      toolCalls: [
        {
          id: 'loop_call',
          name: 'search_campus_events',
          arguments: {
            city: 'Bengaluru',
            date: '2026-09-21',
            topic: 'AI',
            max_results: 5
          }
        }
      ]
    })
  });

  assert.strictEqual(result.status, 'stopped');
  assert.strictEqual(result.reason, 'max_calls_per_tool');
  console.log('PASS max_calls_per_tool:', result.state.toolCallsByName);
}

async function testMaxTurns() {
  const result = await runAgent(RUNAWAY_PROMPT, {
    quiet: true,
    limits: { ...DEFAULT_LIMITS, maxTurns: 3, maxToolCalls: 20, maxCallsPerTool: 20 },
    modelFn: async () => ({
      message: { role: 'assistant', content: 'Trying another turn...' },
      toolCalls: [
        {
          id: 'turn_call',
          name: 'search_campus_events',
          arguments: {
            city: 'Bengaluru',
            date: '2026-09-21',
            topic: 'AI',
            max_results: 5
          }
        }
      ]
    })
  });

  assert.strictEqual(result.status, 'stopped');
  assert.strictEqual(result.reason, 'max_turns');
  console.log('PASS max_turns:', result.state.turns);
}

async function testMaxToolCalls() {
  const result = await runAgent(RUNAWAY_PROMPT, {
    quiet: true,
    limits: { ...DEFAULT_LIMITS, maxTurns: 10, maxToolCalls: 2, maxCallsPerTool: 10 },
    modelFn: async () => ({
      message: { role: 'assistant', content: 'Calling tools repeatedly...' },
      toolCalls: [
        {
          id: 'tc_1',
          name: 'search_campus_events',
          arguments: { city: 'Bengaluru', date: '2026-09-21', topic: 'AI', max_results: 5 }
        }
      ]
    })
  });

  assert.strictEqual(result.status, 'stopped');
  assert.strictEqual(result.reason, 'max_tool_calls');
  console.log('PASS max_tool_calls:', result.state.toolCalls);
}

async function testTooManyFailures() {
  const result = await runAgent(RUNAWAY_PROMPT, {
    quiet: true,
    limits: { ...DEFAULT_LIMITS, maxTurns: 10, maxToolCalls: 10, maxFailures: 2 },
    toolExecutor: async () => {
      throw new Error('Upstream API 503');
    },
    modelFn: async () => ({
      message: { role: 'assistant', content: 'Retrying failed tool...' },
      toolCalls: [
        {
          id: 'fail_call',
          name: 'search_campus_events',
          arguments: { city: 'Bengaluru', date: '2026-09-21', topic: 'AI', max_results: 5 }
        }
      ]
    })
  });

  assert.strictEqual(result.status, 'stopped');
  assert.strictEqual(result.reason, 'too_many_failures');
  console.log('PASS too_many_failures:', result.state.failures);
}

async function testTimeout() {
  const result = await runAgent(RUNAWAY_PROMPT, {
    quiet: true,
    limits: { ...DEFAULT_LIMITS, maxMs: 25, maxTurns: 10, maxToolCalls: 10 },
    modelFn: async () => {
      await new Promise((resolve) => setTimeout(resolve, 40));
      return {
        message: { role: 'assistant', content: 'Slow network response...' },
        toolCalls: [
          {
            id: 'slow_call',
            name: 'search_campus_events',
            arguments: { city: 'Bengaluru', date: '2026-09-21', topic: 'AI', max_results: 5 }
          }
        ]
      };
    }
  });

  assert.strictEqual(result.status, 'stopped');
  assert.strictEqual(result.reason, 'timeout');
  console.log('PASS timeout');
}

async function main() {
  await testMaxCallsPerTool();
  await testMaxTurns();
  await testMaxToolCalls();
  await testTooManyFailures();
  await testTimeout();
  console.log('\nAll runaway-guard tests passed.');
}

main().catch((err) => {
  console.error('TEST FAILED:', err);
  process.exitCode = 1;
});
