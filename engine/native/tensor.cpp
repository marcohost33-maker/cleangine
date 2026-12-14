// Exact scaled integer tensor contraction; trusted local worker only.
#include <gmpxx.h>
#include <cstdint>
#include <cstring>
#include <vector>
#include <algorithm>
struct Stop { int code; };
static uint64_t bits(const mpz_class& a){return a==0?0:mpz_sizeinbase(a.get_mpz_t(),2);}
extern "C" int cg_tensor(unsigned n,const char* const* input,char* output,size_t stride,uint64_t remaining,uint64_t maxbits,uint64_t* count,uint64_t* peak){
    *count=0;*peak=0;
    try {
        if(n<1||n>17||maxbits<64||maxbits>32768||stride<maxbits/4+4||!input||!output)throw Stop{4};
        const unsigned N=n*n;std::vector<mpz_class> a(3*N),tmp(N),out(N);
        auto charge=[&](uint64_t b){if(*count>=remaining)throw Stop{2};++*count;*peak=std::max(*peak,b);if(b>maxbits)throw Stop{3};};
        for(unsigned i=0;i<3*N;++i){if(!input[i]||std::strlen(input[i])>stride-1||a[i].set_str(input[i],16)!=0)throw Stop{4};if(bits(a[i])>maxbits)throw Stop{3};}
        auto term=[&](mpz_class& s,const mpz_class& x,const mpz_class& y){if(x==0||y==0)return;charge(bits(x)+bits(y));mpz_class z=x*y;charge(std::max(bits(s),bits(z))+1);s+=z;};
        for(unsigned k=0;k<n;++k)for(unsigned j=0;j<n;++j)for(unsigned i=0;i<n;++i)term(tmp[k*n+j],a[N+k*n+i],a[i*n+j]);
        for(unsigned k=0;k<n;++k)for(unsigned h=0;h<n;++h)for(unsigned j=0;j<n;++j)term(out[k*n+h],a[2*N+h*n+j],tmp[k*n+j]);
        for(unsigned i=0;i<N;++i)mpz_get_str(output+i*stride,16,out[i].get_mpz_t());
        return 0;
    }catch(const Stop& e){return e.code;}catch(...){return 4;}
}
