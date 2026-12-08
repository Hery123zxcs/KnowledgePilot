import argparse, json, tempfile, time, subprocess, sys, shutil, traceback
from pathlib import Path
BASE = Path(__file__).resolve().parent

def atomic_json(path, value):
    temporary=path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    temporary.replace(path)

def worker(directory, size, llm):
    # Chroma/native HNSW file handles belong exclusively to this process.
    from core import Store, answer, APIError
    cases=json.loads((BASE/'dataset.json').read_text(encoding='utf-8'))
    results=[]
    db=Store(directory/'index')
    for p in (BASE/'examples').glob('*.md'): db.ingest(p.name,p.read_bytes(),size,40)
    for mode in ('bm25','vector','hybrid'):
        for k in (2,5):
            for case in cases:
                start=time.perf_counter(); hits=db.search(case['question'],k,mode)
                found={h['metadata']['name'] for h in hits}; expected=set(case['sources'])
                row=dict(id=case['id'],category=case['category'],size=size,overlap=40,k=k,mode=mode,
                         document_recall=len(found & expected)/len(expected) if expected else None,
                         retrieval_seconds=time.perf_counter()-start,hits=hits,reference_answer=case['answer'])
                if llm:
                    try: row['generation']=answer(case['question'],hits)
                    except (APIError, ValueError) as exc:
                        row['error']=str(exc)
                results.append(row)
                atomic_json(directory/'rows.json',results)

def cleanup(directory):
    # Only remove the exact mkdtemp directory owned by this invocation.
    directory=directory.resolve()
    if directory.parent != Path(tempfile.gettempdir()).resolve() or not directory.name.startswith('knowledgepilot-eval-'):
        raise ValueError('拒绝清理非本次评测临时目录')
    for attempt in range(5):
        try:
            shutil.rmtree(directory)
            return
        except PermissionError:
            if attempt==4: raise
            time.sleep(0.25*(attempt+1))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--llm',action='store_true')
    parser.add_argument('--worker-dir',type=Path,help=argparse.SUPPRESS)
    parser.add_argument('--size',type=int,choices=(200,500),help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.worker_dir is not None:
        worker(args.worker_dir,args.size,args.llm)
        return
    cases=json.loads((BASE/'dataset.json').read_text(encoding='utf-8'))
    results=[]
    output=BASE/'evaluation_results.json'
    # Preserve previous complete/partial results before beginning a new run.
    if output.exists():
        archive=BASE/'reports'/('evaluation_backup_'+str(time.time_ns())+'.json')
        archive.parent.mkdir(exist_ok=True)
        shutil.copy2(output,archive)
    atomic_json(output,results)
    for size in (200,500):
        directory=Path(tempfile.mkdtemp(prefix='knowledgepilot-eval-'))
        command=[sys.executable,str(Path(__file__).resolve()),'--worker-dir',str(directory),'--size',str(size)]
        if args.llm: command.append('--llm')
        primary=None
        try:
            # Inherit stderr so the original worker traceback remains visible.
            process=subprocess.run(command,check=False)
            partial=directory/'rows.json'
            if partial.exists():
                results.extend(json.loads(partial.read_text(encoding='utf-8')))
                atomic_json(output,results)
            if process.returncode:
                raise RuntimeError(f'评测子进程失败（退出码{process.returncode}）；已保存{len(results)}条实际结果，原始错误见上方。')
        except BaseException as exc:
            primary=exc
            raise
        finally:
            # subprocess.run waits for process exit before cleanup.
            try: cleanup(directory)
            except Exception:
                print(f'临时索引清理失败，保留目录：{directory}',file=sys.stderr)
                if primary is None: raise
                traceback.print_exc()
    expected=len(cases)*3*2*2
    if len(results)!=expected: raise RuntimeError(f'结果不完整：{len(results)}/{expected}')
    print('完成',len(results),'次检索；document_recall 是文档级召回，不代表回答准确率。')

if __name__=='__main__': main()
