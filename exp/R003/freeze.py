from identity import confirm
from design import freeze
from models3 import check
from concurrent.futures import ThreadPoolExecutor
if __name__=='__main__':
    with ThreadPoolExecutor(2) as pp:
        a=pp.submit(confirm)
        b=pp.submit(check)
        a.result()
        freeze()
        b.result()
