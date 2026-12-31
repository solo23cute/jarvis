# Wingman: paired phone-to-PC co-pilot

Wingman lets the paired Jarvis phone send a desktop task to the PC assistant.

1. The phone shows the task back to the user.
2. The user must tap **Approve & start on PC** for that exact task.
3. The PC runs the existing desktop screen agent in Wingman mode.
4. Risky actions still require the PC's spoken approval. The user can move the mouse or press Escape to take over; the phone also has a Stop button.

The API is restricted to a currently paired tablet session on the local network. The server rejects a start request unless `confirmed: true` is present. The phone UI does not send that flag until the user presses the explicit approval button.

Wingman uses the existing screen agent, vision model, stop event, and voice-approval system. It does not create a second computer-control engine.
