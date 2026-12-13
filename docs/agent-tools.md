# Agent Tool Plan

Project: Campus Event Helper

User goal:
Find open college events and draft a registration message.

Tools the agent may call:
1. list_open_events
   Purpose: Read events available on a given date.
   Inputs: date
   Output: event names, timings, venue

2. get_event_details
   Purpose: Get rules and registration deadline for one event.
   Inputs: event_id
   Output: rules, fee, deadline

3. draft_registration_message
   Purpose: Draft a message the student can review before sending.
   Inputs: student_name, event_id
   Output: message text

Tools the agent must not call yet:
- send_message
- make_payment
- update_database

Why:
This first version can read and draft. It cannot take high-risk actions.
