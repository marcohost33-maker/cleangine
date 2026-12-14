// Exact positive definiteness for a symmetric integer matrix, with A10-style accounting.
#include <gmpxx.h>
#include <cstdint>
#include <vector>
#include <algorithm>
#include <cstring>
struct Limit { int code; };
struct Meter {
    uint64_t count=0, peak=0, remaining, bits;
    void charge(uint64_t b) { if(count>=remaining) throw Limit{2}; ++count; peak=std::max(peak,b); if(b>bits) throw Limit{3}; }
};
static uint64_t bits(const mpz_class& a) { return a==0?0:mpz_sizeinbase(a.get_mpz_t(),2); }
extern "C" const char* cg_gmp_version(){return gmp_version;}
extern "C" int cg_pd(unsigned n, const char* const* data, uint64_t remaining,uint64_t maxbits,uint64_t* count,uint64_t* peak){
    Meter m{0,0,remaining,maxbits}; int rc=4;
    try {
        if(n<1 || n>16 || maxbits<64 || maxbits>32768 || !data) throw Limit{4};
        std::vector<mpz_class> a(n*n);
        for(unsigned i=0;i<n*n;++i){
            if(!data[i] || std::strlen(data[i])>maxbits/4+3 || a[i].set_str(data[i],16)!=0) throw Limit{4};
            if(bits(a[i])>maxbits) throw Limit{3};
        }
        for(unsigned i=0;i<n;++i) for(unsigned j=0;j<i;++j) if(a[i*n+j]!=a[j*n+i]) throw Limit{4};
        mpz_class prev=1; rc=1;
        for(unsigned k=0;k<n;++k){
            const mpz_class p=a[k*n+k]; if(p<=0){rc=0;break;}
            for(unsigned i=k+1;i<n;++i) for(unsigned j=i;j<n;++j){
                m.charge(bits(p)+bits(a[i*n+j])); mpz_class x=p*a[i*n+j];
                m.charge(bits(a[i*n+k])+bits(a[k*n+j])); mpz_class y=a[i*n+k]*a[k*n+j];
                m.charge(std::max(bits(x),bits(y))+1); mpz_class v=x-y;
                m.charge(std::max(bits(v),bits(prev)));
                if(!mpz_divisible_p(v.get_mpz_t(),prev.get_mpz_t())) throw Limit{5};
                mpz_divexact(v.get_mpz_t(),v.get_mpz_t(),prev.get_mpz_t()); a[i*n+j]=a[j*n+i]=v;
            }
            prev=p;
        }
    } catch(const Limit& e){rc=e.code;} catch(...){rc=4;}
    *count=m.count;*peak=m.peak;return rc;
}
