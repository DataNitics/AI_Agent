const fs = require('fs');
const path = require('path');
const readline = require('readline/promises');
const { stdin: input, stdout: output } = require('process');

// Load tool schemas from the visible schema file so tool boundaries stay in one place.
const schemasPath = path.join(__dirname, 'tools', 'tool_schemas.json');
const allSchemas = JSON.parse(fs.readFileSync(schemasPath, 'utf8'));
const availableTools = allSchemas.filter((schema) =>
  ['search_campus_events', 'save_event_shortlist'].includes(schema.name)
);

// Approval policy for every tool in this repo: safe | approval_required | disabled
const TOOL_POLICY = {
  search_campus_events: 'safe',
  get_event_details: 'safe',
  save_event_shortlist: 'approval_required',
  send_message: 'disabled',
  make_payment: 'disabled',
  update_database: 'disabled'
};

// Default runaway-protection budgets enforced inside the call-result loop.
const DEFAULT_LIMITS = {
  maxTurns: 8,
  maxToolCalls: 12,
  maxCallsPerTool: 4,
  maxMs: 30000,
  maxFailures: 2,
  maxConcurrency: 1
};

const DEFAULT_PROMPT =
  'Find AI campus events in Bengaluru on 2026-09-21 and save a shortlist.';

// Safe read-only mock data for local testing without paid APIs.
const MOCK_EVENTS = [
  {
    event_id: 'evt_ai_clinic_001',
    title: 'AI Project Clinic',
    city: 'Bengaluru',
    date: '2026-09-21',
    topic: 'AI',
    venue: 'Auditorium B',
    source_url: 'https://campus.example.edu/events/ai-clinic'
  },
  {
    event_id: 'evt_web_sprint_002',
    title: 'Web Dev Sprint',
    city: 'Bengaluru',
    date: '2026-09-21',
    topic: 'open source',
    venue: 'Innovation Lab 2',
    source_url: 'https://campus.example.edu/events/web-sprint'
  },
  {
    event_id: 'evt_ml_jam_003',
    title: 'AI Prompting Jam',
    city: 'Pune',
    date: '2026-09-22',
    topic: 'AI',
    venue: 'Seminar Hall 1',
    source_url: 'https://campus.example.edu/events/ml-jam'
  }
];

const SAVED_SHORTLISTS = [];

// Trusted local tool implementations (kept separate from the loop logic).
const tools = {
  search_campus_events: async ({ city, date, topic, max_results }) => {
    if (!city || !date || !topic) {
      return { events: [], error: 'city, date, and topic are required.' };
    }

    const limit = Math.min(Math.max(Number(max_results) || 5, 1), 10);
    const matches = MOCK_EVENTS.filter(
      (event) =>
        event.city.toLowerCase() === String(city).toLowerCase() &&
        event.date === String(date) &&
        event.topic.toLowerCase() === String(topic).toLowerCase()
    ).slice(0, limit);

    return {
      events: matches,
      error: matches.length === 0 ? 'No matching events found.' : ''
    };
  },

  save_event_shortlist: async ({ student_name, list_name, event_ids }) => {
    if (!student_name || !list_name || !Array.isArray(event_ids) || event_ids.length === 0) {
      return {
        shortlist_id: '',
        saved_count: 0,
        status: 'failed',
        error: 'student_name, list_name, and non-empty event_ids are required.'
      };
    }

    const shortlist_id = `sl_${SAVED_SHORTLISTS.length + 1}`;
    const record = { shortlist_id, student_name, list_name, event_ids };
    SAVED_SHORTLISTS.push(record);

    return {
      shortlist_id,
      saved_count: event_ids.length,
      status: 'saved',
      error: ''
    };
  }
};

function getToolPolicy(toolName) {
  return TOOL_POLICY[toolName] || 'disabled';
}

// Parse simple search fields from a natural-language prompt for the offline mock model.
function parseSearchArgs(userText) {
  const lower = userText.toLowerCase();

  let city = 'Bengaluru';
  for (const candidate of ['Bengaluru', 'Pune', 'Delhi', 'Jaipur']) {
    if (lower.includes(candidate.toLowerCase())) {
      city = candidate;
      break;
    }
  }

  const dateMatch = userText.match(/\b\d{4}-\d{2}-\d{2}\b/);
  const date = dateMatch ? dateMatch[0] : '2026-09-21';

  let topic = 'AI';
  for (const candidate of ['open source', 'web3', 'design', 'finance', 'AI']) {
    if (lower.includes(candidate.toLowerCase())) {
      topic = candidate;
      break;
    }
  }

  return { city, date, topic, max_results: 5 };
}

async function askForApproval(toolName, args, reason) {
  console.log('\n=== APPROVAL NEEDED ===');
  console.log('Tool:  ', toolName);
  console.log('Args:  ', JSON.stringify(args, null, 2));
  if (reason) {
    console.log('Reason:', reason);
  }

  const rl = readline.createInterface({ input, output });
  try {
    const choice = (await rl.question('Approve this action? (approve / reject) [or y / n]: '))
      .trim()
      .toLowerCase();
    return choice === 'approve' || choice === 'y' || choice === 'yes';
  } finally {
    rl.close();
  }
}

async function executeToolCall(toolCall, approvalHandler = askForApproval) {
  const toolName = toolCall.name;
  const args = toolCall.arguments || {};
  const policy = getToolPolicy(toolName);

  if (policy === 'disabled') {
    return {
      ok: false,
      error: `Tool is disabled by policy: ${toolName}`,
      tool: toolName
    };
  }

  const tool = tools[toolName];
  if (!tool) {
    return {
      ok: false,
      error: `Unknown tool: ${toolName}`,
      tool: toolName
    };
  }

  if (policy === 'approval_required') {
    const approved = await approvalHandler(toolName, args, toolCall.reason);
    if (!approved) {
      return {
        ok: false,
        rejected: true,
        error: 'Human rejected this tool call',
        tool: toolName
      };
    }
  }

  const result = await tool(args);
  return { ok: true, result };
}

function checkBudget(state, limits, startedAt) {
  if (state.turns >= limits.maxTurns) {
    return 'max_turns';
  }
  if (state.toolCalls >= limits.maxToolCalls) {
    return 'max_tool_calls';
  }
  if (Date.now() - startedAt > limits.maxMs) {
    return 'timeout';
  }
  if (state.failures >= limits.maxFailures) {
    return 'too_many_failures';
  }
  return null;
}

// Mock model call to demonstrate the full call-result loop with an approval gate offline.
// Replace this function with your real LLM SDK call when ready.
async function callModel({ messages, tools: toolSchemas }) {
  const lastMessage = messages[messages.length - 1];

  // Turn 1: search events (safe read-only tool).
  if (lastMessage.role === 'user') {
    const schemaNames = toolSchemas.map((t) => t.name);
    if (!schemaNames.includes('search_campus_events')) {
      return {
        message: { role: 'assistant', content: 'I do not have a tool to search events.' },
        toolCalls: []
      };
    }

    const searchArgs = parseSearchArgs(lastMessage.content);
    return {
      message: {
        role: 'assistant',
        content: `Let me search for ${searchArgs.topic} events in ${searchArgs.city} on ${searchArgs.date}.`
      },
      toolCalls: [
        {
          id: 'call_001',
          name: 'search_campus_events',
          arguments: searchArgs
        }
      ]
    };
  }

  // Turn 2: after reading events, request write tool (approval_required).
  if (lastMessage.role === 'tool' && lastMessage.name === 'search_campus_events') {
    const payload = JSON.parse(lastMessage.content);
    const result = payload.ok ? payload.result : payload;

    if (!payload.ok || result.error) {
      return {
        message: {
          role: 'assistant',
          content: `I could not find matching events: ${result.error}`
        },
        toolCalls: []
      };
    }

    const summary = result.events
      .map((e) => `- ${e.title} (${e.date}, ${e.venue})`)
      .join('\n');

    return {
      message: {
        role: 'assistant',
        content: `I found:\n${summary}\nAsking for approval before saving your shortlist.`
      },
      toolCalls: [
        {
          id: 'call_002',
          name: 'save_event_shortlist',
          reason: 'Saves the matching events to a named shortlist for later review.',
          arguments: {
            student_name: 'Aarav',
            list_name: 'Campus Event Shortlist',
            event_ids: result.events.map((e) => e.event_id)
          }
        }
      ]
    };
  }

  // Turn 3: handle either approval + saved result or human rejection.
  if (lastMessage.role === 'tool' && lastMessage.name === 'save_event_shortlist') {
    const payload = JSON.parse(lastMessage.content);
    if (!payload.ok) {
      return {
        message: {
          role: 'assistant',
          content: `Shortlist was not saved (${payload.error}). No changes were made.`
        },
        toolCalls: []
      };
    }

    return {
      message: {
        role: 'assistant',
        content: `Saved shortlist "${payload.result.shortlist_id}" with ${payload.result.saved_count} event(s).`
      },
      toolCalls: []
    };
  }

  return {
    message: { role: 'assistant', content: 'Done.' },
    toolCalls: []
  };
}

async function runAgent(userMessage, options = {}) {
  const limits = { ...DEFAULT_LIMITS, ...(options.limits || {}) };
  const approvalHandler = options.approvalHandler || askForApproval;
  const modelFn = options.modelFn || callModel;
  const toolExecutor = options.toolExecutor || executeToolCall;
  const quiet = Boolean(options.quiet);
  const log = quiet ? () => {} : console.log;

  const startedAt = Date.now();
  const state = {
    turns: 0,
    toolCalls: 0,
    toolCallsByName: {},
    failures: 0,
    messages: [{ role: 'user', content: userMessage }]
  };

  while (true) {
    const preModelStop = checkBudget(state, limits, startedAt);
    if (preModelStop) {
      return { status: 'stopped', reason: preModelStop, state };
    }

    state.turns += 1;
    const response = await modelFn({
      messages: state.messages,
      tools: availableTools
    });

    log(`\n--- Step ${state.turns} ---`);
    log('MODEL:', response.message.content);
    if (response.toolCalls && response.toolCalls.length > 0) {
      for (const call of response.toolCalls) {
        log(`TOOL CALL: ${call.name} (${getToolPolicy(call.name)})`, call.arguments);
      }
    }

    state.messages.push(response.message);

    if (!response.toolCalls || response.toolCalls.length === 0) {
      return {
        status: 'completed',
        answer: response.message.content,
        state
      };
    }

    const batchSize = Math.max(1, limits.maxConcurrency);
    for (let i = 0; i < response.toolCalls.length; i += batchSize) {
      const batch = response.toolCalls.slice(i, i + batchSize);

      for (const call of batch) {
        const preToolStop = checkBudget(state, limits, startedAt);
        if (preToolStop) {
          return { status: 'stopped', reason: preToolStop, state };
        }

        const countForTool = state.toolCallsByName[call.name] || 0;
        if (countForTool >= limits.maxCallsPerTool) {
          return { status: 'stopped', reason: 'max_calls_per_tool', state };
        }

        state.toolCalls += 1;
        state.toolCallsByName[call.name] = countForTool + 1;
      }

      const settled = await Promise.all(
        batch.map(async (call) => {
          try {
            return { call, result: await toolExecutor(call, approvalHandler) };
          } catch (err) {
            return {
              call,
              result: {
                ok: false,
                error: err.message,
                tool: call.name
              }
            };
          }
        })
      );

      for (const { call, result } of settled) {
        log('TOOL RESULT:', result);

        if (!result.ok && !result.rejected) {
          state.failures += 1;
        }

        state.messages.push({
          role: 'tool',
          toolCallId: call.id,
          name: call.name,
          content: JSON.stringify(result)
        });
      }
    }
  }
}

function printBanner() {
  console.log('============================================');
  console.log('  Campus Event Helper Agent (Offline Demo)  ');
  console.log('============================================');
  console.log('Sample events you can search:');
  for (const event of MOCK_EVENTS) {
    console.log(`  - ${event.topic} | ${event.city} | ${event.date} (${event.title})`);
  }
  console.log('');
}

async function main() {
  printBanner();

  const argPrompt = process.argv.slice(2).join(' ').trim();
  let userMessage = argPrompt;

  if (!userMessage) {
    const rl = readline.createInterface({ input, output });
    try {
      const answer = (
        await rl.question(`What events are you looking for?\n(Press Enter for default: "${DEFAULT_PROMPT}")\n> `)
      ).trim();
      userMessage = answer || DEFAULT_PROMPT;
    } finally {
      rl.close();
    }
  }

  console.log(`\nUSER: ${userMessage}`);

  const outcome = await runAgent(userMessage);
  if (outcome.status === 'stopped') {
    console.log(`\nSTOPPED (${outcome.reason}) after ${outcome.state.turns} turn(s).`);
    return;
  }

  console.log('\nFINAL ANSWER:\n' + outcome.answer);
}

if (require.main === module) {
  main().catch((err) => {
    console.error('AGENT ERROR:', err.message);
    process.exitCode = 1;
  });
}

module.exports = {
  runAgent,
  executeToolCall,
  getToolPolicy,
  parseSearchArgs,
  DEFAULT_LIMITS,
  TOOL_POLICY,
  tools,
  callModel
};
