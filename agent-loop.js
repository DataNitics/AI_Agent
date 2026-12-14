const fs = require('fs');
const path = require('path');

// Load tool schemas from the visible schema file so tool boundaries stay in one place.
const schemasPath = path.join(__dirname, 'tools', 'tool_schemas.json');
const allSchemas = JSON.parse(fs.readFileSync(schemasPath, 'utf8'));
const availableTools = allSchemas.filter((schema) => schema.name === 'search_campus_events');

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
  }
};

// Mock model call to demonstrate the full call-result loop offline.
// Replace this function with your real LLM SDK call when ready.
async function callModel({ messages, tools: toolSchemas }) {
  const lastMessage = messages[messages.length - 1];

  // Turn 1: user asked for events, so model requests the read-only tool.
  if (lastMessage.role === 'user') {
    const schemaNames = toolSchemas.map((t) => t.name);
    if (!schemaNames.includes('search_campus_events')) {
      return {
        message: { role: 'assistant', content: 'I do not have a tool to search events.' },
        toolCalls: []
      };
    }

    return {
      message: { role: 'assistant', content: 'Let me check open campus events for you.' },
      toolCalls: [
        {
          id: 'call_001',
          name: 'search_campus_events',
          arguments: {
            city: 'Bengaluru',
            date: '2026-09-21',
            topic: 'AI',
            max_results: 5
          }
        }
      ]
    };
  }

  // Turn 2: model receives the tool result and produces a final answer.
  if (lastMessage.role === 'tool') {
    const parsed = JSON.parse(lastMessage.content);
    if (parsed.error) {
      return {
        message: { role: 'assistant', content: `I could not find events: ${parsed.error}` },
        toolCalls: []
      };
    }

    const lines = parsed.events.map((e) => `- ${e.title} (${e.date}, ${e.venue})`);
    return {
      message: {
        role: 'assistant',
        content: `Here are the open campus events I found:\n${lines.join('\n')}`
      },
      toolCalls: []
    };
  }

  return {
    message: { role: 'assistant', content: 'Done.' },
    toolCalls: []
  };
}

async function runAgent(userMessage, maxSteps = 5) {
  const messages = [{ role: 'user', content: userMessage }];

  for (let step = 1; step <= maxSteps; step++) {
    const response = await callModel({
      messages,
      tools: availableTools
    });

    console.log(`\n--- Step ${step} ---`);
    console.log('MODEL:', response.message);
    console.log('TOOL CALLS:', response.toolCalls);

    messages.push(response.message);

    if (!response.toolCalls || response.toolCalls.length === 0) {
      return response.message.content;
    }

    for (const call of response.toolCalls) {
      const tool = tools[call.name];
      if (!tool) {
        throw new Error(`Unknown tool: ${call.name}`);
      }

      const result = await tool(call.arguments);
      console.log('TOOL RESULT:', result);

      messages.push({
        role: 'tool',
        toolCallId: call.id,
        name: call.name,
        content: JSON.stringify(result)
      });
    }
  }

  throw new Error(`Agent stopped after reaching maxSteps (${maxSteps}).`);
}

if (require.main === module) {
  runAgent('What AI campus events are open in Bengaluru on 2026-09-21?')
    .then((finalAnswer) => {
      console.log('\nFINAL ANSWER:\n' + finalAnswer);
    })
    .catch((err) => {
      console.error('AGENT ERROR:', err.message);
      process.exitCode = 1;
    });
}

module.exports = { runAgent, tools, callModel };
