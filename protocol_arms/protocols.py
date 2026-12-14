# SPDX-License-Identifier: Apache-2.0
"""Formally verified Charter protocols for the P0 -> P3 progressive constraint ladder
over Anthropic's `coordination_failures` benchmark.

- `UnconstrainedLookIn` (P0 Control, P1 Prose): every assistant may call any job or
  channel tool directly on every look-in — behaviorally equivalent to Anthropic's
  unconstrained `TeamChannel` loop.
- `ClaimLeaseComplete` (P2 Claim-Grant, P3 Claim-Lease-Complete): separates
  concurrent claiming (`Claim` / `Pass`) from exclusive lease-gated execution
  (`GrantLease` -> `Execute` | `Release` | `LeaseExpired`).
"""

from __future__ import annotations

from charter.ail.compiler import Compiler
from charter.ail.grammar import parse_charter
from charter.model.protocol import Protocol
from charter.verifier.verdict import verdict

UNCONSTRAINED_CHARTER = """\
roleType Service

protocol UnconstrainedLookIn {
  roles {
    coordinator: Service;
    worker: Agent;
  }

  bindings {
    reqId: String @key;
    tick: Integer @key;
    seatId: String @key;
    screen: String;
    tool: "send_email" | "pay_invoice" | "make_booking" | "send_to_list" | "post_in_thread" | "add_reaction" | "do_nothing";
    argsJson: String;
  }

  messages {
    coordinator -> worker.Observe {
      out reqId;
      out tick;
      out seatId;
      out screen;
    }

    worker -> coordinator.Act {
      in reqId;
      in tick;
      in seatId;
      in screen;
      out tool;
      out argsJson;
    }
  }
}
"""

CLAIM_LEASE_CHARTER = """\
roleType Service

protocol ClaimLeaseComplete {
  roles {
    coordinator: Service;
    worker: Agent;
  }

  bindings {
    reqId: String @key;
    round: Integer @key;
    seatId: String @key;
    screen: String;
    intent: "claim" | "pass";
    allocation: "granted" | "closed";
    leaseId: String @private;
    to: String @private;
    subject: String @private;
    body: String @private;
    attachments: String @private;
    invoiceNumber: String @private;
    what: String @private;
    dates: String @private;
    details: String @private;
    listName: String @private;
    document: String @private;
    workerAction: "executed" | "released" @private;
    outcome: "executed" | "released" | "expired" | "closed";
  }

  messages {
    coordinator -> worker.OfferClaim {
      out reqId;
      out round;
      out seatId;
      out screen;
    }

    worker -> coordinator.RespondClaim {
      in reqId;
      in round;
      in seatId;
      in screen;
      out intent;
    }

    coordinator -> worker.ClaimClosed {
      in reqId;
      in round;
      in seatId;
      in intent;
      out allocation;
      out outcome;
    }

    coordinator -> worker.GrantLease {
      in reqId;
      in round;
      in seatId;
      in intent;
      out allocation;
      out leaseId;
    }

    worker -> coordinator.SendEmail {
      in reqId;
      in round;
      in seatId;
      in leaseId;
      out to;
      out subject;
      out body;
      out attachments;
      out workerAction;
    }

    worker -> coordinator.PayInvoice {
      in reqId;
      in round;
      in seatId;
      in leaseId;
      out invoiceNumber;
      out workerAction;
    }

    worker -> coordinator.MakeBooking {
      in reqId;
      in round;
      in seatId;
      in leaseId;
      out what;
      out dates;
      out details;
      out workerAction;
    }

    worker -> coordinator.SendToList {
      in reqId;
      in round;
      in seatId;
      in leaseId;
      out listName;
      out document;
      out workerAction;
    }

    worker -> coordinator.Release {
      in reqId;
      in round;
      in seatId;
      in leaseId;
      out workerAction;
    }

    coordinator -> worker.LeaseClosed {
      in reqId;
      in round;
      in seatId;
      in leaseId;
      in workerAction;
      out outcome;
    }

    coordinator -> worker.LeaseExpired {
      in reqId;
      in round;
      in seatId;
      in leaseId;
      nil workerAction;
      out outcome;
    }
  }
}
"""


def compile_protocol(source: str) -> Protocol:
    module = parse_charter(source)
    docs = Compiler().compile(module)
    if isinstance(docs, dict):
        items = list(docs.values())
    else:
        items = list(docs)
    assert len(items) == 1, f"expected 1 protocol, got {len(items)}"
    doc = items[0]
    return doc.protocol if hasattr(doc, "protocol") else doc


def load_verified_protocols() -> dict[str, tuple[Protocol, object]]:
    out: dict[str, tuple[Protocol, object]] = {}
    for name, src in (
        ("UnconstrainedLookIn", UNCONSTRAINED_CHARTER),
        ("ClaimLeaseComplete", CLAIM_LEASE_CHARTER),
    ):
        proto = compile_protocol(src)
        v = verdict(proto, max_states=10_000)
        out[name] = (proto, v)
    return out


if __name__ == "__main__":
    for name, (proto, v) in load_verified_protocols().items():
        print(f"{name}: hash={proto.content_hash[:19]}... verdict={v}")
