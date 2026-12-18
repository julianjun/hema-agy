from design import freeze
from extract import run,EXTERNAL
import os
if __name__=='__main__':
    freeze()
    run(dict.fromkeys(EXTERNAL),os.environ['CUDA_VISIBLE_DEVICES'].split(','))
