from pathlib import Path
import pandas as pd

out = Path('/home/ubuntu/work/tw_grouping/fine_taxonomy/market_regime_analysis_v0860')
e = pd.read_csv(out / 'volume_first_exit_event_detail_v0860.csv')
for c in ['ForwardReturn_5D','BaselineReturn_5D','Lift5D_pp']:
    e[c] = pd.to_numeric(e[c], errors='coerce')
summary = e.groupby('TrendPhase', dropna=False).agg(
    EventN=('PrimaryFineGroup','size'),
    MeanForward5D_pct=('ForwardReturn_5D', lambda s: s.mean()*100),
    MedianForward5D_pct=('ForwardReturn_5D', lambda s: s.median()*100),
    NegativeRate5D=('ForwardReturn_5D', lambda s: (s<0).mean()),
    MeanBaseline5D_pct=('BaselineReturn_5D', lambda s: s.mean()*100),
    MeanLift5D_pp=('Lift5D_pp','mean'),
    MedianLift5D_pp=('Lift5D_pp','median'),
).reindex(['BULL','BEAR','TURN_UP','TURN_DOWN','SIDEWAYS','UNKNOWN'])
summary.to_csv(out / 'volume_first_exit_by_trend_phase_v0860.csv', encoding='utf-8-sig')
print(summary.to_string())
print('\nEvent dates by trend:')
print(e.groupby('TrendPhase')['Date'].agg(['min','max','nunique']).reindex(['BULL','BEAR','TURN_UP','TURN_DOWN','SIDEWAYS','UNKNOWN']).to_string())
g = pd.read_csv(out / 'group_chip_by_market_regime_v0860.csv')
trend = g.groupby('TrendPhase', dropna=False).apply(lambda d: pd.Series({
    'GroupDateN': d['GroupDateN'].sum(),
    'UniqueDateN': d['UniqueDateN'].sum(),
    'MeanGroupAdjReturn1D_pct': 100.0 * (d['MeanGroupAdjReturn1D'] * d['GroupDateN']).sum() / d['GroupDateN'].sum(),
    'MeanGroupPriceUpBreadth_pct': (d['MeanGroupPriceUpBreadth'] * d['GroupDateN']).sum() / d['GroupDateN'].sum(),
    'MeanNDTurnoverNTm': (d['MeanGroupNDTurnoverNTm'].fillna(0) * d['GroupDateN']).sum() / d.loc[d['MeanGroupNDTurnoverNTm'].notna(), 'GroupDateN'].sum() if d['MeanGroupNDTurnoverNTm'].notna().any() else float('nan'),
    'CompleteGroupDateShare': (d['CompleteGroupDateShare'] * d['GroupDateN']).sum() / d['GroupDateN'].sum(),
})).reset_index()
trend.to_csv(out / 'group_chip_by_trend_phase_v0860.csv', index=False, encoding='utf-8-sig')
print('\nGroup chip by TrendPhase:')
print(trend.to_string(index=False))
