// All pairs within four bits share one of five disjoint bands.
// Emit each candidate on its first matching band. No probabilistic search.
#include <vector>
#include <cstdint>
#include <iostream>
using namespace std;
int main() {
    vector<uint64_t> x;
    uint64_t a;
    while(cin.read(reinterpret_cast<char*>(&a),8)) x.push_back(a);
    uint64_t prior[5] = {};
    for(int b=0;b<5;b++){
        vector<vector<int>> buckets(8192);
        prior[b]=uint64_t(b==4?4095:8191)<<(b*13);
        for(int i=0;i<(int)x.size();i++){
            auto &ids=buckets[(x[i]&prior[b])>>(13*b)];
            for(int j:ids) {
                auto diff=x[i]^x[j];
                if(__builtin_popcountll(diff)>4)continue;
                int q=0;while(q<b&&(diff&prior[q]))q++;
                if(q==b) {
                    cout.write(reinterpret_cast<const char*>(&j),4);
                    cout.write(reinterpret_cast<const char*>(&i),4);
                }
            }
            ids.push_back(i);
        }
    }
}
