// Accelerated replay for full initial placement only. Policy indices follow simulator.POLICIES.
#include <vector>
#include <queue>
#include <cmath>
#include <algorithm>
#include <functional>
#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif
using namespace std;
using I=long long;
struct Row { I hits, up, unused, repaid, censored; };
extern "C" EXPORT void replay(int *t,int *init,I *a,Row *out){
 int n=a[0],m=a[1],k=a[2],policy=a[3],w=a[4],h=a[5],b=a[6],period=a[7];
 I gap=a[8],copy=a[9];
 vector<int> prev(m),next(m),resident(m),freq(m),recent(m),future(m),epoch(m,-10000000),origin(m,-1),hits(m);
 int head=-1,tail=-1,active=0;
 auto append=[&](int p){
   if(tail>=0) next[tail]=p; else head=p;
   prev[p]=tail; tail=p; next[p]=-1; resident[p]=1;
 };
 auto remove=[&](int p){
   if(prev[p]>=0) next[prev[p]]=next[p]; else head=next[p];
   if(next[p]>=0) prev[next[p]]=prev[p]; else tail=prev[p];
   resident[p]=0;
 };
 auto finish=[&](int p,bool end){
   if(origin[p]<0) return;
   Row &r=out[origin[p]];
   r.unused+=hits[p]==0; r.repaid+=hits[p]*gap>=copy; r.censored+=end;
   origin[p]=-1;
 };
 for(int j=0;j<k;j++) append(init[j]);
 bool oracle=policy==4||policy==5, best=policy==5;
 using Pair=pair<int,int>;
 priority_queue<Pair,vector<Pair>,greater<Pair>> heap;
 auto rebuild=[&](){
   vector<Pair> items;
   for(int p=head;p>=0;p=next[p]) items.emplace_back(future[p],p);
   heap=decltype(heap)(greater<Pair>(),move(items));
 };
 if(oracle) for(int i=0;i<min(h,n);i++) future[t[i]]++;
 if(best) rebuild();
 for(int i=0;i<n;i++){
   int p=t[i],block=i/period;
   Row &r=out[block];
   if(policy==9){r.hits++;continue;}
   if(policy==0){r.hits+=resident[p];continue;}
   if(oracle){
     future[p]--;
     if(best&&resident[p]) heap.emplace(future[p],p);
     if(i+h<n){
       int q=t[i+h];future[q]++;
       if(best&&resident[q]) heap.emplace(future[q],q);
     }
     if(best&&heap.size()>4u*k+64) rebuild();
   }
   if(policy==2||policy==3||policy==7||policy==8){
     if(i>=w){int q=t[i-w];active-=(--freq[q]==0&&resident[q]);}
     active+=(freq[p]++==0&&resident[p]);
   }
   if(policy==7){recent[p]++;if(i>=b)recent[t[i-b]]--;}
   if(resident[p]){
     r.hits++;hits[p]++;
     if(!best&&p!=tail){remove(p);append(p);}
     continue;
   }
   if(!k) continue;
   int v=head;
   if(best){
     while(!resident[heap.top().second]||future[heap.top().second]!=heap.top().first) heap.pop();
     v=heap.top().second;
   }
   bool promote=false;
   switch(policy){
    case 1: promote=true;break;
    case 2: promote=freq[p]>=a[10];break;
    case 3: promote=(freq[p]-freq[v])*gap*h>2*copy*w;break;
    case 4: case 5: promote=(future[p]-future[v])*gap>2*copy;break;
    case 6:{
      int now=i/a[11],age=now-epoch[p];
      if(age>a[12]) epoch[p]=now; else promote=age>0;
      break;}
    case 7:{
      int prior=min(w,i+1)-b;
      promote=freq[p]>=a[10]||(recent[p]>=a[13]&&(prior<=0||I(recent[p])*prior>a[14]*(freq[p]-recent[p])*b));
      break;}
    case 8: promote=freq[p]>=ceil(2+30*pow(double(active)/k,3));break;
   }
   if(promote){
     finish(v,false);remove(v);epoch[v]=-10000000;
     active+=(freq[p]>0)-(freq[v]>0);
     append(p);origin[p]=block;hits[p]=0;r.up++;
     if(best)heap.emplace(future[p],p);
   }
 }
 for(int p=head;p>=0;p=next[p]) finish(p,true);
}
