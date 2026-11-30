def main():
    import os,sys,json,runpy
    from pathlib import Path
    import select_policy
    stage=Path(os.environ['SO101_CONFIG']).parent
    assert stage.joinpath('stream_live.py').resolve().parent==Path(__file__).resolve().parent
    task=select_policy.configure()
    assert task=='Put medicine bottle B into the blue basket'
    assert os.environ['MEDIFLOW_ARM_SHAPE']=='lowpass' and os.environ['MEDIFLOW_ASYNC_TRACE']=='1'
    # Observe the real policy boundary in addition to the wrapper's instruction assertion.
    import stream_policy
    previous=stream_policy.StreamingTransport.call
    calls=[0]
    def counted(self,name,payload=None):
        result=previous(self,name,payload)
        if name=='predict': calls[0]+=1
        return result
    stream_policy.StreamingTransport.call=counted
    sys.argv=['entry.py','--mode','legacy','--dry-run','--speed','0.4','--duration','180']
    entry=runpy.run_path(str(select_policy.LIVE/'entry.py'),run_name='readonly_dry_entry')
    try: rc=entry['main']()
    finally: print('DRY_TASK',task,'PREDICT_CALLS',calls[0],flush=True)
    raise SystemExit(rc)

if __name__=='__main__': main()
