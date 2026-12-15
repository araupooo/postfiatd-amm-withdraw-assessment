# Postfiatd AMM withdraw safety assessment

Pinned upstream: postfiatorg/postfiatd `0085a1ff885d6a446369cf73a4430f75af22be55`. All file:line citations are at this commit, verified in a local checkout of the pinned commit.

Labels: [source-derived] = read directly from pinned source; [modelled] = deterministic harness model of that source, not a live node run; [unsupported] = not established by this pack.

## Source inventory [source-derived]
- `src/xrpld/app/tx/detail/AMMWithdraw.cpp#L32-L43` checkExtraFeatures requires ammEnabled; getFlagsMask tfWithdrawMask.
- `AMMWithdraw.cpp#L46-L156` preflight: exactly one withdraw sub-type (tfLPToken/tfWithdrawAll/tfOneAssetWithdrawAll/tfSingleAsset/tfTwoAsset/tfOneAssetLPToken/tfLimitLPToken) with strict field combinations else temMALFORMED; invalid pair rejected; same-issue amounts temBAD_AMM_TOKENS; non-positive LPTokenIn temBAD_AMM_TOKENS; invalid amounts/EPrice rejected.
- `AMMWithdraw.cpp#L159-L166` tokensWithdraw: WithdrawAll modes burn all held LP.
- `AMMWithdraw.cpp#L169-L298` preclaim: missing AMM terNO_AMM; empty pool tecAMM_EMPTY; amount over pool balance tecAMM_BALANCE; requireAuth; AMM/individual freeze tecFROZEN; zero held LP tecAMM_BALANCE; LPTokenIn wrong issue temBAD_AMM_TOKENS; withdraw over held tecAMM_INVALID_TOKENS; EPrice wrong issue temBAD_AMM_TOKENS; tfLPToken/tfWithdrawAll recheck both pool assets.
- `AMMWithdraw.cpp#L301-L420` applyGuts: fixAMMv1_1 verifyAndAdjustLPTokenBalance for last-LP rounding; trading fee from getTradingFee; deleteAMMAccountIfEmpty after withdrawal (call at L405, definition L722+).

## Harness cases [modelled]
Deterministic model in `harness/ammwithdraw.py`, unedited output in `evidence/harness.log`, fresh-clone transcript in `evidence/transcript.txt`. Cases cover mode/field matrix, preclaim empty/balance/freeze/held gates, proportional LP withdrawal, last-LP pool emptying, single-asset fee haircut (modelled), and manifest guards (full SHA-256 digests printed).

Key modelled numbers: pool 1000/4000 LP 2000; withdraw 200 LP returns 100+400 leaving 1800 LP; withdraw all 2000 returns 1000+4000 leaving 0 (AMM account deletable).

## Findings
1. **HIGH** [modelled] Last-LP withdrawal empties the pool and triggers AMM account deletion; integrators must handle pool disappearance and LP trustline cleanup. Remediation: treat zero LP balance as terminal pool state.
2. **MEDIUM** [source-derived] Frozen assets block withdrawal of that side (tecFROZEN), potentially trapping LP value during issuer freezes. Remediation: LPs monitor issuer freeze flags; exit before freezes where possible.
3. **MEDIUM** [source-derived] Seven mutually exclusive withdraw modes with strict fields; WithdrawAll takes no amounts. Remediation: SDKs encode mode matrix.
4. **LOW** [source-derived] Over-held/over-pool bounds fail closed (tecAMM_INVALID_TOKENS, tecAMM_BALANCE). Remediation: none.
5. **INFO** [unsupported] Live ammEnabled/fixAMMv1_1 activation, single-asset pricing and EPrice limit rounding are not measured here beyond gating.

## Claim-to-evidence index
- Amendments: [source-derived] AMMWithdraw.cpp#L32-L36, L336-L345; cases preclaim-ok, withdraw-all-last-lp.
- Mode/field matrix: [source-derived] AMMWithdraw.cpp#L46-L156; cases two-asset-valid, no-mode, lptoken-valid, withdraw-all-valid, withdraw-all-with-amount, one-asset-all-valid, limit-lp-valid, same-issue, lp-zero.
- Preclaim gates: [source-derived] AMMWithdraw.cpp#L169-L298; cases preclaim-no-amm, preclaim-empty, withdraw-over-pool, frozen, no-lp-held, withdraw-over-held, lp-wrong-issue, eprice-wrong-issue.
- Withdraw maths: [modelled] proportional; cases withdraw-10pct, withdraw-all-last-lp, withdraw-tiny, single-asset-fee-haircut.
- Reserve / account-deletion interaction: [source-derived] deleteAMMAccountIfEmpty AMMWithdraw.cpp#L405, L722+; cases pool-empty-after-last, withdraw-all-last-lp.
- Resource exhaustion: [modelled] constant-size per withdrawal; case withdraw-tiny.
- Manifest guards: [modelled] cases shrunk-manifest, manifest-tamper, full digests in evidence/harness.log. Live CI tamper-abort: the `tamper-abort` job in `.github/workflows/ci.yml` tampers report.md, expects `sha256sum -c evidence/SHA256SUMS` to fail with output "ABORT before regeneration: manifest verification failed as expected", then restores and re-verifies; the `verify` job step "Verify committed manifest before regeneration" gates harness/regeneration the same way.

## Reproduction
`git clone <repo> && cd <repo> && sha256sum -c evidence/SHA256SUMS && bash run_all.sh; echo exit=$?` — see `evidence/transcript.txt`. CI verifies the committed manifest before regeneration and runs a live tamper-abort job. Exit 0, `harness=PASS`.
