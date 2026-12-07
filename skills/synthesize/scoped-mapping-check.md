Audit the two transcriptions separately. `source_fidelity` compares the law
only to the cited source. `target_fidelity` compares the predictor only to
the actual claim. A predictor can faithfully transcribe a scientifically
wrong target: it should not add a variable or condition simply because the
correct law needs it. Check the meaning of variables, direction, units and
stated fixed inputs. `case_admissibility` checks the assignments against
the stated domain and case without adding assumptions. When the arithmetic
witness is null, return `not_applicable` for case admissibility.
