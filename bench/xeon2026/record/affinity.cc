#include <omp.h>
#include <sched.h>
#include <cstdio>
#include <cstring>
#include <set>
#include <vector>
#include <utility>
#include <fstream>
#include <string>
extern "C" int MKL_Get_Max_Threads();
extern "C" void MKL_Get_Version_String(char*,int);
int from_topology(int cpu,const char* field){
    std::ifstream f("/sys/devices/system/cpu/cpu"+std::to_string(cpu)+"/topology/"+field);
    int v=-1; f >> v; return v;
}
int main(){
    char mkl[512]={};
    MKL_Get_Version_String(mkl,sizeof(mkl));
    std::printf("%s\nMKL max threads %d, OMP max threads %d, OMP places %d\n",
                mkl,MKL_Get_Max_Threads(),omp_get_max_threads(),omp_get_num_places());
    if (MKL_Get_Max_Threads()!=64 || omp_get_max_threads()!=64 ||
        omp_get_num_places()!=64 || std::strstr(mkl,"2025.3")==nullptr) return 1;
    std::vector<int> cpus(64,-1);
    #pragma omp parallel
    { if (omp_get_num_threads()==64) cpus.at(omp_get_thread_num())=sched_getcpu(); }
    std::set<std::pair<int,int>> cores;
    int counts[2]={0,0};
    for(int t=0;t<64;++t){
        int cpu=cpus[t], socket=from_topology(cpu,"physical_package_id"),core=from_topology(cpu,"core_id");
        std::printf("thread %d CPU %d package %d core %d\n",t,cpu,socket,core);
        if(cpu<0 || socket<0 || socket>1 || core<0) return 2;
        ++counts[socket];
        cores.insert({socket,core});
    }
    std::printf("Distinct physical cores: %zu, per socket: %d, %d\n",cores.size(),counts[0],counts[1]);
    if(cores.size()!=64 || counts[0]!=32 || counts[1]!=32) return 3;
    return 0;
}
