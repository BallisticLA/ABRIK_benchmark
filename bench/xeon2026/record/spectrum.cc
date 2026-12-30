// Export all singular values of the actual dense inputs. No vector or timing comparison.
#include <mkl.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

using std::runtime_error;
using std::vector;
static_assert(sizeof(MKL_INT)==8 && sizeof(double)==8 && std::numeric_limits<double>::is_iec559);

static long double squared(const vector<double>& x) {
    long double total=0;
    for (double v : x) total+=static_cast<long double>(v)*v;
    return total;
}

static vector<double> spectrum(MKL_INT n, vector<double>& a) {
    // The input files store rows. LAPACKE handles the conversion for DGESDD.
    vector<double> s(n);
    double u=0, vt=0;
    auto rc=LAPACKE_dgesdd(LAPACK_ROW_MAJOR,'N',n,n,a.data(),n,s.data(),&u,n,&vt,n);
    if (rc) throw runtime_error("DGESDD info "+std::to_string(rc));
    if (!std::is_sorted(s.rbegin(),s.rend()) ||
        !std::all_of(s.begin(),s.end(),[](double x){return std::isfinite(x) && x>=0;}))
        throw runtime_error("invalid singular values");
    return s;
}

int main(int argc, char** argv) try {
    std::cout << "MKL threads " << mkl_get_max_threads() << "\n";
    if (argc==2 && std::string(argv[1])=="--test") {
        vector<double> a={0,-3,0,0,0,5,4,0,0};
        auto s=spectrum(3,a);
        for (int i=0;i<3;++i) if (std::abs(s[i]-(5-i))>1.e-13) throw runtime_error("self-test");
        std::cout << "DGESDD values-only test passed\n";
        return 0;
    }
    if (argc!=4) throw runtime_error("expected input.bin order output.csv");
    std::ifstream in(argv[1],std::ios::binary);
    int64_t dims[2]={};
    in.read(reinterpret_cast<char*>(dims),sizeof(dims));
    int64_t n=std::stoll(argv[2]);
    if (!in || (n!=10000 && n!=11083) || dims[0]!=n || dims[1]!=n ||
        std::filesystem::file_size(argv[1])!=16+8*static_cast<uintmax_t>(n)*n)
        throw runtime_error("input dimensions");
    vector<double> a(n*n);
    if (!in.read(reinterpret_cast<char*>(a.data()),n*n*8)) throw runtime_error("short input");
    const auto norm2=squared(a);
    if (!(norm2>0 && std::isfinite(norm2))) throw runtime_error("input norm");
    auto s=spectrum(n,a);
    auto diff=std::abs(squared(s)/norm2-1.L);
    if (diff>1.e-12L) throw runtime_error("squared norm mismatch");
    if (std::filesystem::exists(argv[3])) throw runtime_error("output already exists");
    std::ofstream out(argv[3]);
    out.exceptions(std::ios::failbit|std::ios::badbit);
    out << std::setprecision(20) << "# Input matrix: " << argv[1] << "\n"
        << "# Order: " << n << "\n# Input Frobenius norm squared: " << norm2 << "\n"
        << "# Intel oneMKL DGESDD jobz=N, double, ILP64\n"
        << "i,sigma\n" << std::setprecision(17);
    for (int64_t i=0; i<n; ++i) out << i+1 << ',' << s[i] << '\n';
    out.close();
    std::cout << std::setprecision(17) << "Values " << n << ", first " << s.front()
              << ", last " << s.back() << ", relative squared norm difference " << diff << '\n';
    return 0;
} catch (const std::exception& e) {
    std::cerr << "Spectrum export failed: " << e.what() << '\n';
    return 1;
}
