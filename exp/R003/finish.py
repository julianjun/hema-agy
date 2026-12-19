"""Collect and verify only after the corresponding finite tasks returned."""
from pathlib import Path
import sys,os,json,shutil,traceback
from concurrent.futures import ThreadPoolExecutor
out=Path(os.environ['LAB_RUN_DIR'])
def publish(dest,night,atlas_ok):
    import report3
    dest=Path(os.path.relpath(dest))
    path=report3.ROUND/'results.md'
    current=path.read_text()
    images=report3.ROUND/'charts'
    images.mkdir(exist_ok=True)
    def gallery(e):
        entries=[]
        titles={'E1_overview':'全套线性基准','E1_heads':'线性与原型对照','E1_cka':'逐层 CKA','E1_geometry':'留出侧表征诊断',
            'E2_drops':'外源重染掉分','E2_layers':'重染逐层变化','E2_alignment':'无标签对齐诊断','E2_readout':'重染与颜色读出',
            'E3_training':'六路训练曲线','E3_losses':'图像与局部损失','E3_entropy':'图像与局部原型熵','E4_dev':'开发集演化','E4_overview':'13 模型统一对比','E4_delta':'相对 B0 的变化','E4_readout':'重染与类内颜色','E4_geometry':'表征诊断'}
        for key,label in titles.items():
            if key.startswith(e+'_') and (dest/f'{key}.pdf').exists():
                shutil.copy2(dest/f'{key}.pdf',images)
                entries.append(f'- [{label}](charts/{key}.pdf#page=1) — 指标和单位见各分面。')
        if atlas_ok:
            paths={'E1':['KU/reverse','C4/reverse','WB/reverse','S1/reverse'],'E2':['shift_Ace8','shift_WB'],'E4':['V1/KU/reverse','V2/WB/reverse','V3/S1/reverse','V4/C4/reverse','V5/S3/reverse']}
            for key in paths.get(e,[]):
                p=Path(os.path.relpath((dest/'atlas'/f'{key}.png').resolve()))
                if p.exists():entries.append(f'- [样本对照 {key}]({p}) — 本机图，编号对应逐样本文件。')
        return '\n'.join(entries)
    pieces=current.split('\n## ')
    updated=[]
    for part in pieces:
        e=part.split(' ',1)[0]
        if e not in (['E3','E4'] if night else ['E1','E2']):
            updated.append(part);continue
        if '<!-- R003 summary -->' in part or '停下问你' in part:
            updated.append(part);continue
        if e=='E3':
            train=next(Path('runs/R003/E3').glob('*main/B0/steps.jsonl')).parents[1]
            import pandas as pd
            rows=[]
            for m in report3.NEW:
                v=pd.read_json(train/m/'steps.jsonl',lines=True)
                assert v.step.tolist()==list(range(1,4001)) and (train/m/'done').exists()
                # V1 records these two diagnostics at step 1 and every 50 steps.
                sparse=['rank_fraction','condition'] if m=='V1' else []
                if sparse:
                    probe=(v.step==1)|(v.step%50==0)
                    assert v.loc[~probe,sparse].isna().all().all()
                    assert report3.np.isfinite(v.loc[probe,sparse].to_numpy()).all()
                assert report3.np.isfinite(v.drop(columns=sparse).to_numpy()).all()
                rows.append([m,len(v),v.time.median(),v.time.quantile(.95),v.wait.median()*1000,v.reserved.max(),v.loss.iloc[-1]])
            table='**表 3-2　4000 步训练记录**\n\n每路一个种子。更新耗时为秒，等待为每步数据等待中位数（毫秒），显存为预留峰值。不同损失函数数值不可直接比较。\n\n'+report3.markdown(pd.DataFrame(rows,columns=['模型','步','中位数','P95','等待','GiB','末步损失']),False)
        else:table=(dest/f'{e}.md').read_text()
        intro={'E1':'7 个现成模型完成协议评测。IDB1 对五折等权平均。','E2':'按同一受试样本和干净训练头计分。逐行配对核对见 paired_checks.csv。','E3':'六路均完成 4000 步，并各保存四个 EMA 权重。','E4':'统一使用 4000 步主表，13 模型合表和分项 CSV 已生成。'}[e]
        expected={'E1':'跨域落差按相同标签及目标计算，见分项表和 matched_drop.csv。','E2':'原图与完整重构的宏 F1 和前景 Dice 落差见 self 各行。','E3':'六路均通过 200 步门槛。','E4':'每 1000 步开发分和最终测试分分别列出。'}[e]
        lines=part.splitlines()
        for i,line in enumerate(lines):
            if line.startswith('- **状态**'):lines[i]='- **状态**：'+('完成' if atlas_ok or e=='E3' else '部分完成')
            if line.startswith('- **一句话摘要**'):lines[i]='- **一句话摘要**：'+intro
            if line.startswith('- **对照跑前预期**'):lines[i]='- **对照跑前预期**：'+expected
        part='\n'.join(lines)
        head,details=part.split('### 工程与复现细节',1)
        head=head.split('### 精选图表与实拍样例')[0]
        detail=f'\n- 汇总目录 `{dest}/`。详细计数、逐类和分组表、混淆矩阵和可靠性图分别见 denominators.csv、classification_classes.csv、groups.csv、diagnostics.pdf。'
        if e=='E3':detail=f'\n- 主训目录 `{train}/`。'
        if e=='E2':
            detail+='\n- 来源诊断复用协议六库 KU、Ace、HR、Cyto、CytoData、MDS，按同一成熟细胞类型在六库间均衡取样。供体仍为 D1、Raabin、HR、MDS。低通与高通的频率界限为每像素 1/12 周期，高通加 127.5 后截断。'
            detail+='\n- 原图和 α=0 分开前向，E1 与 E2 使用相同头，批次与数值舍入存在差异。掉分以 E2 同批原图为基准。'
        if e=='E1':
            detail+='\n- 线性分类用归一化特征和 L2 正则，跨域少样本线性头向源参数作强度 1 的 L2 约束。原型取单位向量，置信度按余弦分数乘 10 后归一。大视野切 1024 像素方窗，边缘反射补齐，拼回计数排除补边。BN 与 1×1 卷积用每格真值面积占比监督。'
            detail+='\n- WB 与 KRD 每侧固定抽至多 384 图，每图 64 个位置用于读出。空间熵和注意力熵在 geometry.csv 分列。原始 stats.json 的 entropy 字段在 ViT 上为注意力熵，空间熵取自 readout.npz。'
        updated.append(head.rstrip()+'\n\n<!-- R003 summary -->\n'+table+'\n\n### 精选图表与实拍样例\n'+gallery(e)+'\n\n### 工程与复现细节'+details.rstrip()+detail+'\n')
    result='\n## '.join(updated)
    if night and '运行中\n' not in result:result=result.replace('结果（运行中）','结果（只记事实）')
    assert path.read_text()==current
    temp=dest/'results.tmp'
    temp.write_text(result)
    temp.replace(path)
def finish(dest,night=None):
    import collect3,atlas3,charts3,verify3,report3
    import torch
    torch.set_num_threads(1)
    dest.mkdir(exist_ok=True,parents=True)
    collect3.main(dest,night)
    def gallery():
        try:
            atlas3.make(dest/'atlas',night)
            return True
        except Exception:
            traceback.print_exc();return False
    with ThreadPoolExecutor(3) as p:
        if night:
            import audit3
            audit=p.submit(audit3.audit_tests,night)
            audit3.audit_dev(night).to_csv(dest/'audit_dev.csv',index=False)
        a=p.submit(gallery)
        v=p.submit(verify3.verify,dest,night)
        charts3.chart(dest,night)
        report3.tables(dest,night)
        v.result()
        verify3.diagnostics(dest,night)
        ok=a.result()
        if night:audit.result().to_csv(dest/'audit_tests.csv',index=False)
    publish(dest,night,ok)
    if ok:(dest/'complete').touch()
    return ok
if __name__=='__main__':
    if sys.argv[1:2]==['--publish-existing']:
        # Reuse the already verified tables and local galleries in a fresh run.
        src=Path(sys.argv[2]).resolve()
        assert (src/'verified').exists() and (src/'E4.md').is_file()
        assert len(list((src/'atlas').glob('*/*/*.png')))==90
        for key in ['audit_tests.csv','audit_dev.csv','diagnostics.pdf','main_macro.csv','main_fg.csv']:
            assert (src/key).stat().st_size>0
        for p in src.iterdir():
            if p.name in ['meta.json','log.txt','mpl','complete','results.tmp']:continue
            (out/p.name).symlink_to(p)
        publish(out,True,True)
        (out/'complete').touch()
        sys.exit(0)
    sys.exit(int(not finish(out,Path(sys.argv[1]) if len(sys.argv)>1 else None)))
