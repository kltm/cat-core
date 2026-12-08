"""The blackboard service.

It receives what happens on the ledger and in request repositories. In this
first form it checks each webhook's signature, records what arrived, lists on
start what arrived while it was stopped, and enacts nothing.
"""
