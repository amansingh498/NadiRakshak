import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';

const resources = {
  en: {
    translation: {
      nav: {
        map: 'River Map',
        report: 'Report',
        authority: 'Authority',
        impact: 'Impact',
        standards: 'Standards',
        prsTrends: 'PRS 2018-2025',
        track: 'Track #',
        signIn: 'Sign In',
        signOut: 'Sign Out',
      },
      ghat: {
        title: 'Ghat Bathing Safety Advisory',
        informationalNotice: 'Informational, not an official advisory.',
        safe: 'SAFE FOR BATHING',
        caution: 'CAUTION ADVISED',
        hazardous: 'UNSAFE / HAZARDOUS',
      },
      prs: {
        title: 'CPCB Polluted River Stretches (2018 - 2025 Trend)',
        subtitle:
          'Official CPCB September 2025 classification (BOD > 3.0 mg/L) and comparative assessment.',
        delisted: 'Delisted',
        improved: 'Improved',
        unchanged: 'Unchanged',
        worse: 'Worse',
        newlyIdentified: 'Newly Identified',
        loading: 'Loading CPCB stretch data...',
        empty: 'No CPCB 2025 stretches loaded yet.',
      },
    },
  },
  hi: {
    translation: {
      nav: {
        map: 'नदी मानचित्र',
        report: 'शिकायत दर्ज करें',
        authority: 'अधिकारी डैशबोर्ड',
        impact: 'प्रभाव',
        standards: 'मानक',
        prsTrends: 'पीआरएस 2018-2025',
        track: 'शिकायत ट्रैक',
        signIn: 'साइन इन',
        signOut: 'साइन आउट',
      },
      ghat: {
        title: 'घाट स्नान सुरक्षा सलाह',
        informationalNotice: 'केवल सूचनात्मक, यह आधिकारिक सरकारी सलाह नहीं है।',
        safe: 'स्नान के लिए सुरक्षित',
        caution: 'सावधानी आवश्यक',
        hazardous: 'स्नान के लिए असुरक्षित',
      },
      prs: {
        title: 'सीपीसीबी प्रदूषित नदी खंड (2018 - 2025 प्रवृत्ति)',
        subtitle:
          'आधिकारिक सीपीसीबी सितंबर 2025 वर्गीकरण (बीओडी > 3.0 मिलीग्राम/लीटर) और तुलनात्मक आकलन।',
        delisted: 'सूची से बाहर',
        improved: 'सुधार हुआ',
        unchanged: 'अपरिवर्तित',
        worse: 'स्थिति बिगड़ी',
        newlyIdentified: 'नया चिन्हित',
        loading: 'सीपीसीबी डेटा लोड हो रहा है...',
        empty: 'अभी कोई सीपीसीबी 2025 डेटा लोड नहीं है।',
      },
    },
  },
};

i18n.use(initReactI18next).init({
  resources,
  lng: 'en',
  fallbackLng: 'en',
  interpolation: {
    escapeValue: false,
  },
});

export default i18n;
