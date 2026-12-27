"""Learn to push an object onto a mark from phone videos, without teleoperation.

track.py   video -> where the object and the fingers were, in centimetres on the table
learn.py   those positions -> a small policy, tested on a virtual table
arm.py     table centimetres <-> SO-101 motor angles, learned by touching a few points
robot.py   runs the policy on the arm, with a camera above the table
"""
