// Diagnostic replay only. Same LinOp chain as the pinned speed harness.
// Record the two CholQRQ flags on failing seeds without editing the library.
#include "RandLAPACK.hh"
#include "rl_blaspp.hh"
#include "rl_lapackpp.hh"
#include "rl_linops.hh"
#include "rl_svd_residual.hh"
#include "ext_matrix_io.hh"
#include <RandBLAS.hh>
#include <cmath>
#include <cstdlib>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <limits>
#include <stdexcept>
#include <iostream>

using RNG = r123::Philox4x32;
using Dense = RandLAPACK::linops::DenseLinOp<double>;

struct Meter {
    using scalar_t = double;
    const int64_t n_rows, n_cols;
    Dense& inner;
    int64_t products=0;
    explicit Meter(Dense& a): n_rows(a.n_rows), n_cols(a.n_cols), inner(a) {}
    double fro_nrm() {return inner.fro_nrm();}
    void operator()(Layout layout, Op trans_A, Op trans_B, int64_t m, int64_t n, int64_t k,
                    double alpha, const double* B, int64_t ldb, double beta, double* C, int64_t ldc) {
        products += n;
        inner(layout,trans_A,trans_B,m,n,k,alpha,B,ldb,beta,C,ldc);
    }
    void operator()(Side side, Layout layout, Op trans_A, Op trans_B, int64_t m, int64_t n, int64_t k,
                    double alpha, const double* B, int64_t ldb, double beta, double* C, int64_t ldc) {
        products += side==Side::Left ? n : m;
        inner(side,layout,trans_A,trans_B,m,n,k,alpha,B,ldb,beta,C,ldc);
    }
};

int main(int argc,char** argv) try {
    if (argc<4) throw std::runtime_error("expected input, diagnostic CSV and failed seeds");
    auto mat=BenchIO::load_matrix<double>(argv[1],1.0);
    if (mat.is_sparse || mat.m!=10000 || mat.n!=10000) throw std::runtime_error("wrong data");
    Dense A(mat.m,mat.n,mat.data(),mat.m,Layout::ColMajor);
    const double norm=A.fro_nrm();
    const double tol=std::pow(std::numeric_limits<double>::epsilon(),.85);
    std::ofstream out(argv[2]);
    out.exceptions(std::ios::failbit | std::ios::badbit);
    out << "run,requested_rank,returned_k,products,solver_return,RF_chol_fail,QB_chol_fail,output_triplets_available\n";
    for (int i=3; i<argc; ++i) {
        auto seed=static_cast<uint32_t>(std::stoul(argv[i]));
        if (seed>=5) throw std::runtime_error("seed outside experiment");
        RandLAPACK::PLUL<double> stab(false,false);
        RandLAPACK::RS<double,RNG> rs(stab,2,1,false,false);
        RandLAPACK::CholQRQ<double> orth_rf(false,false);
        RandLAPACK::RF<double,RNG> rf(rs,orth_rf,false,false);
        RandLAPACK::CholQRQ<double> orth_qb(false,false);
        RandLAPACK::QB<double,RNG> qb(rf,orth_qb,false,false);
        RandLAPACK::RSVD<double,RNG> alg(qb,32);
        Meter counted(A);
        auto state=RandBLAS::RNGState<RNG>(seed);
        int64_t rank=10000;
        double *U=nullptr, *V=nullptr, *S=nullptr;
        int status=alg.call(counted,norm,rank,tol,U,S,V,state);
        out << seed << ",10000," << rank << ',' << counted.products << ',' << status
            << ',' << orth_rf.chol_fail << ',' << orth_qb.chol_fail
            << ',' << ((U && V && S) ? rank : 0) << std::endl;
        std::free(U); std::free(V); std::free(S);
    }
    out.close();
    return 0;
} catch(const std::exception& e) {
    std::cerr << e.what() << std::endl;
    return 1;
}
