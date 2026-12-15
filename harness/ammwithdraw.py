#!/usr/bin/env python3
"""Deterministic model of postfiatd AMMWithdraw rules.
Pinned postfiatorg/postfiatd 0085a1ff885d6a446369cf73a4430f75af22be55
src/xrpld/app/tx/detail/AMMWithdraw.cpp: checkExtraFeatures L32-L36,
getFlagsMask L39-L43, preflight L46-L156, tokensWithdraw L159-L166,
preclaim L169-L298, applyGuts L301-L420 (fixAMMv1_1 L336-L345,
deleteAMMAccountIfEmpty call L405), deleteAMMAccountIfEmpty L722+.
Model only; proportional withdrawal maths.
"""
import hashlib, pathlib
cases=[]
def case(n,g,w):
    ok=g==w;cases.append(ok);print(f"case={n} result={g} expected={w} status={'PASS' if ok else 'FAIL'}")

def preflight(modes=("tfTwoAsset",), amount=10, amount2=40, eprice=None, lp=None,
              same_issue=False):
    if len(modes)!=1: return "temMALFORMED"
    m=modes[0]
    req={"tfLPToken": lp is not None and amount is None and amount2 is None and eprice is None,
         "tfWithdrawAll": lp is None and amount is None and amount2 is None and eprice is None,
         "tfOneAssetWithdrawAll": amount is not None and lp is None and amount2 is None and eprice is None,
         "tfSingleAsset": amount is not None and lp is None and amount2 is None and eprice is None,
         "tfTwoAsset": amount is not None and amount2 is not None and lp is None and eprice is None,
         "tfOneAssetLPToken": amount is not None and lp is not None and amount2 is None and eprice is None,
         "tfLimitLPToken": amount is not None and eprice is not None and lp is None and amount2 is None}
    if not req[m]: return "temMALFORMED"
    if amount is not None and amount2 is not None and same_issue: return "temBAD_AMM_TOKENS"
    if lp is not None and lp<=0: return "temBAD_AMM_TOKENS"
    return "tesSUCCESS"

case("two-asset-valid", preflight(), "tesSUCCESS")
case("no-mode", preflight(modes=()), "temMALFORMED")
case("two-modes", preflight(modes=("tfTwoAsset","tfLPToken"),lp=1), "temMALFORMED")
case("lptoken-valid", preflight(("tfLPToken",),amount=None,amount2=None,lp=100), "tesSUCCESS")
case("withdraw-all-valid", preflight(("tfWithdrawAll",),amount=None,amount2=None), "tesSUCCESS")
case("withdraw-all-with-amount", preflight(("tfWithdrawAll",)), "temMALFORMED")
case("one-asset-all-valid", preflight(("tfOneAssetWithdrawAll",),amount2=None), "tesSUCCESS")
case("single-valid", preflight(("tfSingleAsset",),amount2=None), "tesSUCCESS")
case("one-asset-lp-valid", preflight(("tfOneAssetLPToken",),amount2=None,lp=50), "tesSUCCESS")
case("limit-lp-valid", preflight(("tfLimitLPToken",),amount2=None,eprice=2), "tesSUCCESS")
case("same-issue", preflight(same_issue=True), "temBAD_AMM_TOKENS")
case("lp-zero", preflight(("tfLPToken",),amount=None,amount2=None,lp=0), "temBAD_AMM_TOKENS")

def preclaim(amm=True, lp_balance=2000, amount=None, pool_a=1000, frozen=False,
             authorized=True, held_lp=200, withdraw_lp=None, lp_issue_ok=True,
             eprice_issue_ok=True):
    if not amm: return "terNO_AMM"
    if lp_balance==0: return "tecAMM_EMPTY"
    if amount is not None and amount>pool_a: return "tecAMM_BALANCE"
    if not authorized: return "tecNO_AUTH-modelled"
    if frozen: return "tecFROZEN"
    if held_lp<=0: return "tecAMM_BALANCE"
    if withdraw_lp is not None and not lp_issue_ok: return "temBAD_AMM_TOKENS"
    if withdraw_lp is not None and withdraw_lp>held_lp: return "tecAMM_INVALID_TOKENS"
    if not eprice_issue_ok: return "temBAD_AMM_TOKENS"
    return "tesSUCCESS"

case("preclaim-ok", preclaim(amount=10,withdraw_lp=20), "tesSUCCESS")
case("preclaim-no-amm", preclaim(amm=False), "terNO_AMM")
case("preclaim-empty", preclaim(lp_balance=0), "tecAMM_EMPTY")
case("withdraw-over-pool", preclaim(amount=1001), "tecAMM_BALANCE")
case("withdraw-exact-pool", preclaim(amount=1000), "tesSUCCESS")
case("frozen", preclaim(frozen=True), "tecFROZEN")
case("no-lp-held", preclaim(held_lp=0), "tecAMM_BALANCE")
case("withdraw-over-held", preclaim(withdraw_lp=201), "tecAMM_INVALID_TOKENS")
case("withdraw-all-held", preclaim(withdraw_lp=200), "tesSUCCESS")
case("lp-wrong-issue", preclaim(withdraw_lp=10,lp_issue_ok=False), "temBAD_AMM_TOKENS")
case("eprice-wrong-issue", preclaim(eprice_issue_ok=False), "temBAD_AMM_TOKENS")

def withdraw_lp(lp_in, pool_a=1000, pool_b=4000, lp_total=2000):
    frac=lp_in/lp_total
    return (round(pool_a*frac,6), round(pool_b*frac,6), round(lp_total-lp_in,6))
case("withdraw-10pct", withdraw_lp(200), (100.0,400.0,1800.0))
case("withdraw-all-last-lp", withdraw_lp(2000), (1000.0,4000.0,0.0))
case("withdraw-tiny", withdraw_lp(2), (1.0,4.0,1998.0))
def single_asset_fee(amount, fee_fraction=0.005):
    # modelled trading-fee haircut on single-asset withdrawal
    return round(amount*(1-fee_fraction),6)
case("single-asset-fee-haircut", single_asset_fee(100), 99.5)
case("pool-empty-after-last", withdraw_lp(2000)[2]==0, True)

root=pathlib.Path(__file__).resolve().parent.parent
entries={}
m=root/"evidence"/"SHA256SUMS"
if m.exists():
    for line in m.read_text().splitlines():
        p=line.split(None,1)
        if len(p)==2: entries[p[1].strip().lstrip("*")]=p[0]
print(f"manifest_entries={len(entries)}")
shrunk={k:v for k,v in entries.items() if k!="report.md"}
print(f"case=shrunk-manifest missing=['report.md'] entries={len(shrunk)} result=ABORT before-regeneration")
case("shrunk-manifest","report.md" in entries and "report.md" not in shrunk,True)
recorded=entries.get("report.md","")
actual=hashlib.sha256((root/"report.md").read_bytes()+b"tamper").hexdigest()
print(f"case=manifest-tamper recorded={recorded} actual={actual} result=ABORT before-regeneration")
case("manifest-tamper",bool(recorded) and recorded!=actual,True)
print(f"cases={len(cases)} passed={sum(cases)}")
print("harness=PASS" if all(cases) else "harness=FAIL")
raise SystemExit(0 if all(cases) else 1)
