import axios from 'axios'  
  
const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || '/api'  
  
const api = axios.create({  
  baseURL: apiBaseUrl,  
  withCredentials: true,  
  headers: {  
    'Content-Type': 'application/json',  
  },  
})  
  
api.interceptors.response.use(  
  (response) => response,  
  (error) => {  
    // Only redirect to login if:  
    // 1. We get a 401 error  
    // 2. We're NOT already on the login/register page  
    // 3. The request was NOT to /auth/me (initial auth check)  
    if (  
      error.response?.status === 401 &&   
      !window.location.pathname.includes('/login') &&  
      !window.location.pathname.includes('/register') &&  
      !error.config.url.includes('/auth/me')  
    ) {  
      window.location.href = '/login'  
    }  
    return Promise.reject(error)  
  }  
)  
  
export default api 
