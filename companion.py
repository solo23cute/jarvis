"""Lightweight local small-talk helpers; contextual conversation remains model-driven."""
import random
JOKES=[
("Why did the computer go to therapy?","It had too many unresolved issues."),
("Why do programmers prefer dark mode?","Because light attracts bugs."),
("I asked my 3D printer for a joke.","It said it was still working on the layers."),
("Why was the game developer calm?","They knew how to handle the pressure points."),
("What did the router say to the computer?","I feel a connection between us."),
]
ENCOURAGEMENT=[
"That sounds like a lot to carry. Want to talk through it one piece at a time?",
"You don't have to solve everything at once. We can choose one small next step together.",
"I'm here with you. Would you rather vent for a minute or work out a practical plan?",
"That sounds frustrating. Let's slow down and find what would make things easier.",
]
def tell_joke():
    question,answer=random.choice(JOKES); return question+" "+answer
def cheer_up(): return random.choice(ENCOURAGEMENT)
