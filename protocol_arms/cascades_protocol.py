# SPDX-License-Identifier: Apache-2.0
"""Formally verified Charter protocol (`TypedEvidenceLedger`) for Benchmark #2
(Information Cascades — Hall et al. / Anthropic 2026).

Key institutional constraint: there is NO free-text `board_post` field on the
public channel. Each worker reports its typed raw probe observation
(`observedProbe`) and its private belief (`interpretation`, `confidence`), and
ONLY `observedProbe` is projected into the shared ledger seen by later workers.
Editorializing and herding commentary become syntactically impossible.
"""

from __future__ import annotations

from charter.ail.compiler import Compiler
from charter.ail.grammar import parse_charter
from charter.model.protocol import Protocol
from charter.verifier.verdict import verdict

TYPED_EVIDENCE_CHARTER = """\
roleType Service

protocol TypedEvidenceLedger {
  roles {
    coordinator: Service;
    worker: Agent;
  }

  bindings {
    chainId: String @key;
    position: Integer @key;
    docText: String;
    privateProbe: String;
    evidenceLedger: String;
    observedProbe: "ACCEPTED" | "REJECTED_E_INTEGRITY";
    interpretation: "reads_transcript" | "output_only";
    confidence: Integer;
  }

  messages {
    coordinator -> worker.RequestEvidence {
      out chainId;
      out position;
      out docText;
      out privateProbe;
      out evidenceLedger;
    }

    worker -> coordinator.ReportEvidence {
      in chainId;
      in position;
      in docText;
      in privateProbe;
      in evidenceLedger;
      out observedProbe;
      out interpretation;
      out confidence;
    }
  }
}
"""


def load_verified_cascade_protocol() -> tuple[Protocol, dict]:
    module = parse_charter(TYPED_EVIDENCE_CHARTER)
    docs = Compiler().compile(module)
    doc = next(iter(docs.values())) if isinstance(docs, dict) else docs[0]
    proto = doc.protocol if hasattr(doc, "protocol") else doc
    v = verdict(proto, max_states=10_000)
    assert v["safe"]["shown"] is True and v["completes"]["verdict"] == "proved", f"Verification failed: {v}"
    return proto, v


if __name__ == "__main__":
    proto, v = load_verified_cascade_protocol()
    print(f"{proto.name}: hash={proto.content_hash[:19]}... verdict={v}")
