import runpy
from probe import *
import os
if __name__=='__main__':
    runpy.run_path('exp/R001/stains.py',run_name='__main__')
    runpy.run_path('exp/R001/views.py',run_name='__main__')
    p=Path(os.environ['LAB_RUN_DIR'])
    z=torch.tensor([0,0,1,2,2],device='cuda')
    assert torch.equal(metrics(confusion(z,z,3))[0],torch.ones(3,device='cuda'))
    x=np.eye(3)[np.arange(36)%3]
    clf=linear(x,np.arange(36)%3,np.arange(24),np.arange(24,30),p/'fit.json')
    assert np.array_equal(clf.predict(x[30:]),np.arange(6)%3)
    net=dense_fit(torch.randn(8,8,8,8,device='cuda'),torch.randint(3,(8,64,64),device='cuda'),np.arange(6),np.arange(6,8),3,p/'seg.json',epochs=1)
    print('metrics and both training paths OK')
