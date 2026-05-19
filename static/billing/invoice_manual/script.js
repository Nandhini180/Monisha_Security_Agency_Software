const seed = JSON.parse(document.getElementById("invoiceSeed").textContent);
const logoPaths = {
    msa: window.MSA_INVOICE_LOGO,
    tss: window.TSS_INVOICE_LOGO,
    a9: window.A9_INVOICE_LOGO,
};
const kdlLogoPath = window.KDL_INVOICE_LOGO;
const storageKey = "msa_billing_invoice_forms_v2";
const tssCompanyAddress = "Plot No.15, Door No.97/102,\nKamaraj Colony, Ellayamudali Street,\nKorukkupet, Chennai - 600021";
const oldTssCompanyAddresses = [
    "No.1/155, Mettu Street,\nDr.Ambedkar Nagar,\nThiruvottiyur, Chennai - 600019.",
    "No.1/155, Mettu Street,\nDr.Ambedkar Nagar,\nThiruvottiyur, Chennai - 600019",
];

const fallbackCompany = {
    id: "default-company",
    code: "MSA",
    name: "MONISHA SECURITY AGENCY",
    gstNumber: "33ABKPU0969M1ZZ",
    panNumber: "ABKPU0969M",
    address: "No.619, T.H. Road,\nThai Apartment (Basement)\nTondiarpet, Chennai - 600081.",
};
const fallbackBank = {
    bankName: "HDFC Bank, Washermanpet",
    accountNumber: "50200017988830",
    ifscNumber: "HDFC0000688",
    micrNumber: "600240030",
};
const a9Bank = {
    bankName: "HDFC Bank, Washermanpet",
    accountNumber: "50200083158125",
    ifscNumber: "HDFC0000688",
    micrNumber: "600240030",
};
const fallbackDeclaration = "We declare that this invoice shows actual price of the services described and that all particulars are true";
const fallbackClient = {
    id: "default-client",
    companyId: fallbackCompany.id,
    name: "THE SHIPPING CORPORATION OF INDIA LTD",
    gstNumber: "33AAACT1524F1ZX",
    address: "JAWAHAR BUILDING\n17, RAJAJI SALAI, CHENNAI - 600001",
};
const fallbackSite = {
    id: "default-site",
    companyId: fallbackCompany.id,
    clientId: fallbackClient.id,
    name: "Shipping Corporation - Chennai",
    address: fallbackClient.address,
    invoiceType: "gst",
};

const companyProfiles = {
    msa: {
        key: "msa",
        code: "MSA",
        invoicePrefix: "M",
        displayName: "MONISHA SECURITY AGENCY",
        legalName: "M/S. MONISHA SECURITY AGENCY",
        signatureName: "MONISHA SECURITY AGENCY",
        address: "No.619, T.H. Road,\nThai Apartment (Basement)\nTondiarpet, Chennai - 600081.",
        gstNumber: "33ABKPU0969M1ZZ",
        panNumber: "ABKPU0969M",
        mobile: "044-48501183",
        email: "",
        bank: fallbackBank,
        logoPath: logoPaths.msa,
        logoClass: "msa-logo",
        columns: "hsn",
        serviceLabel: "CHARGES FOR PROVIDING SERVICES AT",
        hsnCode: "998513",
    },
    tss: {
        key: "tss",
        code: "TSS",
        invoicePrefix: "T",
        displayName: "Thirumalai Security Service",
        legalName: "M/S. Thirumalai Security Service,",
        signatureName: "THIRUMALAI SECURITY SERVICE",
        address: tssCompanyAddress,
        gstNumber: "33AALFT0132H1ZI",
        panNumber: "AALFT0132H",
        mobile: "044-25742099",
        email: "",
        bank: {
            ...fallbackBank,
            accountNumber: "50200048356712",
        },
        logoPath: logoPaths.tss,
        logoClass: "tss-logo",
        columns: "hsn",
        serviceLabel: "MANPOWER OUTSOURCING SERVICE",
        hsnCode: "998525",
    },
    a9: {
        key: "a9",
        code: "A9",
        invoicePrefix: "A",
        displayName: "A9 SECURITY AND ALLIED SERVICES",
        legalName: "M/S. A9 SECURITY AND ALLIED SERVICES",
        signatureName: "A9 SECURITY AND ALLIED SERVICES",
        address: "No:117, Ground Floor,\nSpencer Plaza II, #796 Anna Salai,\nChennai - 600002.",
        gstNumber: "33ASTPS0023Q2Z7",
        panNumber: "ASTPS0023Q",
        mobile: "044-42809299",
        email: "",
        bank: a9Bank,
        logoPath: logoPaths.a9,
        logoClass: "a9-logo",
        columns: "hsn",
        serviceLabel: "Security Manpower Service",
        hsnCode: "998525",
    },
};

const data = {
    companies: seed.companies.length ? seed.companies : [fallbackCompany],
    clients: seed.clients.length ? seed.clients : [fallbackClient],
    sites: seed.sites.length ? seed.sites : [fallbackSite],
    previousInvoices: seed.previousInvoices || [],
    existingInvoiceNumbers: seed.existingInvoiceNumbers || [],
};
data.companies = data.companies.map((company) => {
    const profile = companyProfile(company);
    return {
        ...company,
        name: profile.displayName,
        gstNumber: profile.gstNumber,
        panNumber: profile.panNumber,
        address: profile.address,
    };
});

const els = {
    month: document.getElementById("invoiceMonth"),
    monthLabel: document.getElementById("monthLabel"),
    invoiceCount: document.getElementById("invoiceCount"),
    list: document.getElementById("invoiceList"),
    previewCard: document.getElementById("invoicePreviewCard"),
    preview: document.getElementById("invoicePreview"),
    selectedNo: document.getElementById("selectedInvoiceNo"),
    selectedMeta: document.getElementById("selectedInvoiceMeta"),
    generate: document.getElementById("generateFormBtn"),
    gst: document.getElementById("gstInvoiceBtn"),
    manual: document.getElementById("manualInvoiceBtn"),
    copyPrevious: document.getElementById("copyPreviousBtn"),
    edit: document.getElementById("editBtn"),
    delete: document.getElementById("deleteBtn"),
    download: document.getElementById("downloadBtn"),
    print: document.getElementById("printBtn"),
    drawer: document.getElementById("editDrawer"),
    form: document.getElementById("editForm"),
    closeEdit: document.getElementById("closeEditBtn"),
    cancelEdit: document.getElementById("cancelEditBtn"),
    reset: document.getElementById("resetBtn"),
    addLine: document.getElementById("addLineBtn"),
    lineEditor: document.getElementById("lineEditor"),
};

let state = loadState();
const requestedInvoiceId = new URLSearchParams(window.location.search).get("invoice") || "";
const shouldOpenEditor = new URLSearchParams(window.location.search).get("edit") === "1";
let selectedId = requestedInvoiceId || state.selectedId || "";
let editingId = "";

function loadState() {
    try {
        const saved = JSON.parse(localStorage.getItem(storageKey));
        if (saved && Array.isArray(saved.invoices)) {
            return saved;
        }
    } catch (error) {
        console.warn("Unable to load invoice forms", error);
    }
    return { invoices: [], selectedId: "" };
}

function saveState() {
    state.selectedId = selectedId;
    state.invoices = sortInvoicesAscending(state.invoices || []);
    delete state.lastMsaSerial;
    localStorage.setItem(storageKey, JSON.stringify(state));
}

function pad(value) {
    return String(value).padStart(2, "0");
}

function currentMonth() {
    const today = new Date(seed.today);
    return `${today.getFullYear()}-${pad(today.getMonth() + 1)}`;
}

function monthRange(monthValue) {
    const [year, month] = monthValue.split("-").map(Number);
    const start = new Date(year, month - 1, 1);
    const end = new Date(year, month, 0);
    return {
        start: start.toISOString().slice(0, 10),
        end: end.toISOString().slice(0, 10),
        invoiceDate: end.toISOString().slice(0, 10),
        label: `${start.toLocaleString("en-US", { month: "short" }).toUpperCase()}-${year}`,
        display: `${formatDate(start)} TO ${formatDate(end)}`,
    };
}

function billPeriodDisplay(startValue, endValue) {
    return `${formatDate(startValue)} TO ${formatDate(endValue)}`;
}

function previousMonth(monthValue) {
    const [year, month] = monthValue.split("-").map(Number);
    const date = new Date(year, month - 2, 1);
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}`;
}

function financialYear(dateValue) {
    const date = new Date(dateValue);
    const year = date.getFullYear();
    const start = date.getMonth() + 1 >= 4 ? year : year - 1;
    return `${start}-${String(start + 1).slice(-2)}`;
}

function extractMsaSerial(invoiceNumber) {
    const match = String(invoiceNumber || "").trim().match(/^M(\d{4})$/);
    return match ? Number(match[1]) || 0 : 0;
}

function extractTssSerial(invoiceNumber) {
    const match = String(invoiceNumber || "").trim().match(/^T(\d{3})$/);
    return match ? Number(match[1]) || 0 : 0;
}

function extractA9Serial(invoiceNumber) {
    const match = String(invoiceNumber || "").trim().match(/^A(\d{3})$/);
    return match ? Number(match[1]) || 0 : 0;
}

function invoiceSortValue(invoice) {
    const serial = extractMsaSerial(invoice?.invoiceNumber) || extractTssSerial(invoice?.invoiceNumber) || extractA9Serial(invoice?.invoiceNumber);
    return serial || Number.MAX_SAFE_INTEGER;
}

function compareInvoicesAscending(left, right) {
    const leftSerial = invoiceSortValue(left);
    const rightSerial = invoiceSortValue(right);
    if (leftSerial !== rightSerial) return leftSerial - rightSerial;
    return String(left?.invoiceNumber || "").localeCompare(String(right?.invoiceNumber || ""), undefined, { numeric: true });
}

function sortInvoicesAscending(invoices) {
    return [...invoices].sort(compareInvoicesAscending);
}

function nextMsaSerial() {
    const invoiceNumbers = [
        ...(state.invoices || []).map((invoice) => invoice.invoiceNumber),
        ...(data.previousInvoices || []).map((invoice) => invoice.invoiceNumber),
        ...(data.existingInvoiceNumbers || []),
    ];
    const usedSerials = new Set(invoiceNumbers.map(extractMsaSerial).filter(Boolean));
    let serial = 1;
    while (usedSerials.has(serial)) serial += 1;
    return serial;
}

function reserveNextMsaNumber() {
    const serial = nextMsaSerial();
    return `M${String(serial).padStart(4, "0")}`;
}

function nextTssSerial() {
    const invoiceNumbers = [
        ...(state.invoices || []).map((invoice) => invoice.invoiceNumber),
        ...(data.previousInvoices || []).map((invoice) => invoice.invoiceNumber),
        ...(data.existingInvoiceNumbers || []),
    ];
    const usedSerials = new Set(invoiceNumbers.map(extractTssSerial).filter(Boolean));
    let serial = 1;
    while (usedSerials.has(serial)) serial += 1;
    return serial;
}

function reserveNextTssNumber() {
    const serial = nextTssSerial();
    return `T${String(serial).padStart(3, "0")}`;
}

function nextA9Serial() {
    const invoiceNumbers = [
        ...(state.invoices || []).map((invoice) => invoice.invoiceNumber),
        ...(data.previousInvoices || []).map((invoice) => invoice.invoiceNumber),
        ...(data.existingInvoiceNumbers || []),
    ];
    const usedSerials = new Set(invoiceNumbers.map(extractA9Serial).filter(Boolean));
    let serial = 1;
    while (usedSerials.has(serial)) serial += 1;
    return serial;
}

function reserveNextA9Number() {
    const serial = nextA9Serial();
    return `A${String(serial).padStart(3, "0")}`;
}

function invoiceNumberMatchesProfile(invoiceNumber, profile) {
    if (profile.key === "msa") return /^M\d{4}$/.test(String(invoiceNumber || ""));
    if (profile.key === "tss") return /^T\d{3}$/.test(String(invoiceNumber || ""));
    if (profile.key === "a9") return /^A\d{3}$/.test(String(invoiceNumber || ""));
    return Boolean(invoiceNumber);
}

function nextInvoiceNumber(type, dateValue, company = firstCompany()) {
    const profile = companyProfile(company);
    if (profile.key === "msa") {
        return reserveNextMsaNumber();
    }
    if (profile.key === "tss") {
        return reserveNextTssNumber();
    }
    if (profile.key === "a9") {
        return reserveNextA9Number();
    }
    const prefix = type === "manual" ? `${profile.code}/MAN` : profile.invoicePrefix;
    const fy = financialYear(dateValue);
    const base = `${prefix}/${fy}/`;
    const serial = state.invoices.reduce((max, invoice) => {
        if (!invoice.invoiceNumber.startsWith(base)) return max;
        return Math.max(max, Number(invoice.invoiceNumber.split("/").pop()) || 0);
    }, 0) + 1;
    return `${base}${String(serial).padStart(3, "0")}`;
}

function byId(rows, id) {
    return rows.find((row) => String(row.id) === String(id));
}

function firstCompany() {
    return data.companies.find((company) => companyProfile(company).key === "msa") || data.companies[0] || fallbackCompany;
}

function firstClient(companyId = firstCompany().id) {
    return data.clients.find((client) => String(client.companyId) === String(companyId)) || data.clients[0] || fallbackClient;
}

function firstSite(companyId = firstCompany().id, clientId = firstClient(companyId).id) {
    return data.sites.find((site) => String(site.companyId) === String(companyId) && String(site.clientId) === String(clientId)) || data.sites[0] || fallbackSite;
}

function escapeHtml(value) {
    return String(value ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

function formatDate(value) {
    if (!value) return "";
    const date = value instanceof Date ? value : new Date(value);
    if (Number.isNaN(date.getTime())) return value;
    return date.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" }).replace(/ /g, "-");
}

function formatMoney(value) {
    return (Number(value) || 0).toLocaleString("en-IN", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
    });
}

function plainCompanyName(value) {
    return String(value || "").toLowerCase().replace(/[^a-z0-9]/g, "");
}

function companyProfile(companyOrInvoice) {
    const name = plainCompanyName(companyOrInvoice?.name || companyOrInvoice?.companyName || "");
    const code = plainCompanyName(companyOrInvoice?.code || "");
    if (code === "tss" || code === "tsa" || name === "tss" || name.includes("thirumalai")) return companyProfiles.tss;
    if (code === "a9" || name.includes("a9security")) return companyProfiles.a9;
    return companyProfiles.msa;
}

function companyProfileById(companyId) {
    return companyProfile(byId(data.companies, companyId) || firstCompany());
}

function compactAddress(value) {
    return String(value || "").toLowerCase().replace(/[^a-z0-9]/g, "");
}

function isOldTssCompanyAddress(value) {
    const compact = compactAddress(value);
    return oldTssCompanyAddresses.some((address) => compact === compactAddress(address));
}

function applyCompanyDefaults(target, company) {
    const profile = companyProfile(company || target);
    target.companyName = profile.displayName;
    target.companyAddress = profile.address;
    target.companyGst = profile.gstNumber;
    target.companyPan = profile.panNumber;
    target.companyMobile = profile.mobile;
    target.companyEmail = profile.email;
    target.bankName = profile.bank.bankName;
    target.bankAccount = profile.bank.accountNumber;
    target.bankIfsc = profile.bank.ifscNumber;
    target.bankMicr = profile.bank.micrNumber;
    return target;
}

function defaultLineDescription(profile, site, client) {
    const place = (site?.name || client?.name || "").trim();
    if (profile.key === "msa") return `${profile.serviceLabel} ${place}`.trim().toUpperCase();
    if (profile.key === "a9") return `${profile.serviceLabel}\ni. Basic Wages\nii EPF Admin Charges\niii.ESI (INR per day)\niv. Bonus (INR per day)`;
    if (profile.key === "tss") return `${profile.serviceLabel}\nSECURITY GUARD`;
    return profile.serviceLabel;
}

function formattedProfileName(invoice) {
    return companyProfile(invoice).legalName;
}

function lineAmount(line) {
    const amount = Number(line.amount);
    if (Number.isFinite(amount) && amount !== 0) return roundMoney(amount);
    const ratePerDay = Number(line.ratePerDay) || 0;
    const dutyDays = Number(line.dutyDays) || 0;
    const persons = Number(line.numberOfPersons) || 1;
    if (ratePerDay && dutyDays) return roundMoney(ratePerDay * dutyDays * persons);
    return roundMoney(Number(line.ratePerMonth) || 0);
}

function newId() {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
        return window.crypto.randomUUID();
    }
    return `invoice-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function numberToWordsIndian(num) {
    const ones = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"];
    const tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"];
    const twoDigits = (n) => n < 20 ? ones[n] : `${tens[Math.floor(n / 10)]}${n % 10 ? ` ${ones[n % 10]}` : ""}`.trim();
    const threeDigits = (n) => {
        const hundred = Math.floor(n / 100);
        const rest = n % 100;
        return `${hundred ? `${ones[hundred]} Hundred` : ""}${rest ? `${hundred ? " " : ""}${twoDigits(rest)}` : ""}`.trim();
    };
    if (num === 0) return "Zero Only";
    let remaining = Math.floor(num);
    const parts = [];
    const crore = Math.floor(remaining / 10000000);
    remaining %= 10000000;
    const lakh = Math.floor(remaining / 100000);
    remaining %= 100000;
    const thousand = Math.floor(remaining / 1000);
    remaining %= 1000;
    if (crore) parts.push(`${twoDigits(crore)} Crore`);
    if (lakh) parts.push(`${twoDigits(lakh)} Lakh`);
    if (thousand) parts.push(`${twoDigits(thousand)} Thousand`);
    if (remaining) parts.push(threeDigits(remaining));
    return `${parts.join(" ")} Only`;
}

function amountInWords(amount) {
    const rounded = Math.round((Number(amount) || 0) * 100) / 100;
    const rupees = Math.floor(rounded);
    const paise = Math.round((rounded - rupees) * 100);
    if (!paise) return `Rupees ${numberToWordsIndian(rupees)}`;
    return `Rupees ${numberToWordsIndian(rupees).replace(/ Only$/, "")} and ${numberToWordsIndian(paise).replace(/ Only$/, "")} Paise Only`;
}

function calculate(invoice) {
    const taxable = invoice.lines.reduce((sum, line) => sum + lineAmount(line), 0);
    const cgst = invoice.invoiceType === "gst" ? roundMoney(taxable * ((Number(invoice.cgstRate) || 0) / 100)) : 0;
    const sgst = invoice.invoiceType === "gst" ? roundMoney(taxable * ((Number(invoice.sgstRate) || 0) / 100)) : 0;
    const igst = invoice.invoiceType === "gst" ? roundMoney(taxable * ((Number(invoice.igstRate) || 0) / 100)) : 0;
    const beforeRound = roundMoney(taxable + cgst + sgst + igst);
    const roundOff = Number(invoice.roundOff) || 0;
    return { taxable: roundMoney(taxable), cgst, sgst, igst, beforeRound, roundOff, total: roundMoney(beforeRound + roundOff) };
}

function roundMoney(value) {
    return Math.round((Number(value) || 0) * 100) / 100;
}

function normalizeInvoice(invoice) {
    if (!invoice) return invoice;
    const monthValue = invoice.billMonth || currentMonth();
    const range = monthRange(monthValue);
    const company = byId(data.companies, invoice.companyId) || firstCompany();
    const profile = companyProfile(company);
    invoice.billStart = invoice.billStart || range.start;
    invoice.billEnd = invoice.billEnd || range.end;
    invoice.companyName = invoice.companyName || profile.displayName;
    invoice.companyAddress = invoice.companyAddress || profile.address;
    if (profile.key === "tss" && isOldTssCompanyAddress(invoice.companyAddress)) {
        invoice.companyAddress = profile.address;
    }
    invoice.companyGst = invoice.companyGst || profile.gstNumber;
    invoice.showCompanyGst = invoice.showCompanyGst ?? invoice.invoiceType === "gst";
    invoice.companyPan = invoice.companyPan || profile.panNumber;
    invoice.companyMobile = invoice.companyMobile ?? profile.mobile;
    invoice.companyEmail = invoice.companyEmail ?? profile.email;
    if (profile.key === "msa" || profile.key === "tss" || profile.key === "a9") {
        invoice.companyMobile = profile.mobile;
        invoice.companyEmail = "";
    }
    invoice.bankName = invoice.bankName || profile.bank.bankName;
    invoice.bankAccount = invoice.bankAccount || profile.bank.accountNumber;
    if (profile.key === "tss" && invoice.bankAccount === fallbackBank.accountNumber) {
        invoice.bankAccount = profile.bank.accountNumber;
    }
    if (profile.key === "a9" && (!invoice.bankAccount || invoice.bankAccount === fallbackBank.accountNumber)) {
        invoice.bankName = profile.bank.bankName;
        invoice.bankAccount = profile.bank.accountNumber;
        invoice.bankIfsc = profile.bank.ifscNumber;
        invoice.bankMicr = profile.bank.micrNumber;
    }
    invoice.bankIfsc = invoice.bankIfsc || profile.bank.ifscNumber;
    invoice.bankMicr = invoice.bankMicr || profile.bank.micrNumber;
    invoice.declaration = invoice.declaration || fallbackDeclaration;
    invoice.buyerOrderNumber = invoice.buyerOrderNumber || "";
    invoice.buyerOrderDate = invoice.buyerOrderDate || "";
    invoice.showClientGst = invoice.showClientGst ?? invoice.invoiceType === "gst";
    invoice.lines = Array.isArray(invoice.lines) ? invoice.lines : [];
    invoice.lines.forEach((line) => {
        line.ratePerDay = Number(line.ratePerDay) || (Number(line.dutyDays) ? roundMoney((Number(line.amount) || 0) / (Number(line.dutyDays) || 1) / (Number(line.numberOfPersons) || 1)) : 0);
    });
    return invoice;
}

function selectedInvoice() {
    return normalizeInvoice(state.invoices.find((invoice) => invoice.id === selectedId) || null);
}

function createInvoice(type, source = null, monthValue = els.month.value || currentMonth(), openAfterCreate = true) {
    const company = source?.companyId ? byId(data.companies, source.companyId) || firstCompany() : firstCompany();
    const client = source?.clientId ? byId(data.clients, source.clientId) || firstClient(company.id) : firstClient(company.id);
    const site = source?.siteId ? byId(data.sites, source.siteId) || firstSite(company.id, client.id) : firstSite(company.id, client.id);
    const profile = companyProfile(company);
    const range = monthRange(monthValue);
    const invoiceType = type || site.invoiceType || "gst";
    const lines = source?.lines?.length
        ? source.lines.map((line) => ({
            description: line.description,
            hsnCode: line.hsnCode || profile.hsnCode,
            numberOfPersons: Number(line.numberOfPersons) || 0,
            ratePerMonth: Number(line.ratePerMonth) || 0,
            ratePerDay: Number(line.ratePerDay) || 0,
            dutyDays: Number(line.dutyDays) || 0,
            amount: Number(line.amount) || Number(line.ratePerMonth) || 0,
        }))
        : [{
            description: defaultLineDescription(profile, site, client),
            hsnCode: profile.hsnCode,
            numberOfPersons: 1,
            ratePerMonth: 0,
            ratePerDay: 0,
            dutyDays: 0,
            amount: 0,
        }];

    const invoice = {
        id: newId(),
        invoiceType,
        invoiceNumber: nextInvoiceNumber(invoiceType, range.invoiceDate, company),
        invoiceDate: range.invoiceDate,
        billMonth: monthValue,
        billStart: range.start,
        billEnd: range.end,
        status: "Generated",
        companyId: company.id,
        clientId: client.id,
        siteId: site.id,
        companyName: profile.displayName,
        companyAddress: profile.address,
        companyGst: profile.gstNumber,
        showCompanyGst: invoiceType === "gst",
        companyPan: profile.panNumber,
        companyMobile: profile.mobile,
        companyEmail: profile.email,
        clientName: client.name,
        clientAddress: site.address || client.address || fallbackClient.address,
        clientGst: invoiceType === "gst" ? client.gstNumber || "" : "",
        showClientGst: invoiceType === "gst",
        siteName: site.name,
        placeOfSupply: source?.placeOfSupply || "Tamil Nadu",
        buyerOrderNumber: source?.buyerOrderNumber || "",
        buyerOrderDate: source?.buyerOrderDate || "",
        cgstRate: invoiceType === "gst" ? Number(source?.cgstRate ?? 9) : 0,
        sgstRate: invoiceType === "gst" ? Number(source?.sgstRate ?? 9) : 0,
        igstRate: invoiceType === "gst" ? Number(source?.igstRate ?? 0) : 0,
        roundOff: Number(source?.roundOff || 0),
        bankName: profile.bank.bankName,
        bankAccount: profile.bank.accountNumber,
        bankIfsc: profile.bank.ifscNumber,
        bankMicr: profile.bank.micrNumber,
        declaration: source?.declaration || fallbackDeclaration,
        remarks: source?.remarks || "",
        lines,
    };
    state.invoices.unshift(invoice);
    selectedId = invoice.id;
    saveState();
    render();
    if (openAfterCreate) openEditor();
}

function copyPreviousMonth() {
    const targetMonth = els.month.value || currentMonth();
    const sourceMonth = previousMonth(targetMonth);
    const found = state.invoices.filter((invoice) => invoice.billMonth === sourceMonth);
    const previousSeed = data.previousInvoices[0];

    if (!found.length && !previousSeed) {
        createInvoice("gst", null, targetMonth);
        return;
    }

    if (found.length) {
        found.forEach((invoice) => createInvoice(invoice.invoiceType, invoice, targetMonth));
    } else {
        createInvoice(previousSeed.invoiceType || "gst", previousSeed, targetMonth);
    }
}

function renderList() {
    const monthValue = els.month.value || currentMonth();
    const invoices = sortInvoicesAscending(state.invoices.filter((invoice) => invoice.billMonth === monthValue));
    els.monthLabel.textContent = monthRange(monthValue).label;
    els.invoiceCount.textContent = `${invoices.length} invoice${invoices.length === 1 ? "" : "s"}`;

    if (!invoices.length) {
        els.list.innerHTML = `<div class="empty-list">No invoices generated for this month.</div>`;
        return;
    }

    els.list.innerHTML = invoices.map((invoice) => {
        const totals = calculate(invoice);
        return `
            <button type="button" class="invoice-list-item ${invoice.id === selectedId ? "selected" : ""}" data-id="${invoice.id}">
                <span><strong>${escapeHtml(invoice.invoiceNumber)}</strong><small>${escapeHtml(invoice.clientName)}</small></span>
                <span><em>${formatMoney(totals.total)}</em><small>${escapeHtml(invoice.status)}</small></span>
            </button>
        `;
    }).join("");
}

function renderPreview() {
    const invoice = selectedInvoice();
    els.previewCard.hidden = !invoice;
    els.previewCard.classList.toggle("is-empty", !invoice);
    [els.edit, els.download, els.print].forEach((button) => {
        button.disabled = false;
    });
    els.delete.disabled = false;

    if (!invoice) {
        els.selectedNo.textContent = "No invoice selected";
        els.selectedMeta.textContent = "Generate GST or manual invoice to preview it here.";
        els.preview.innerHTML = `<div class="empty-preview">Choose GST or Manual to generate an editable invoice form automatically.</div>`;
        return;
    }

    const totals = calculate(invoice);
    const profile = companyProfile(invoice);
    const isGstInvoice = invoice.invoiceType === "gst";
    const showCompanyGst = isGstInvoice || Boolean(invoice.showCompanyGst);
    const showClientGst = isGstInvoice || Boolean(invoice.showClientGst);
    const tableColgroup = isGstInvoice
        ? `<colgroup><col style="width:4.2%"><col style="width:44.5%"><col style="width:10.2%"><col style="width:9.5%"><col style="width:9.5%"><col style="width:9.8%"><col style="width:12.3%"></colgroup>`
        : `<colgroup><col style="width:4.2%"><col style="width:31.8%"><col style="width:22.9%"><col style="width:10.2%"><col style="width:9.5%"><col style="width:9.8%"><col style="width:11.6%"></colgroup>`;
    const taxRows = invoice.invoiceType === "gst"
        ? `
            ${Number(invoice.cgstRate) ? `<tr class="invoice-summary-row tax-line"><td></td><td colspan="4"></td><td class="right bold">CGST @ ${invoice.cgstRate}%</td><td class="right">${formatMoney(totals.cgst)}</td></tr>` : ""}
            ${Number(invoice.sgstRate) ? `<tr class="invoice-summary-row tax-line"><td></td><td colspan="4"></td><td class="right bold">SGST @ ${invoice.sgstRate}%</td><td class="right">${formatMoney(totals.sgst)}</td></tr>` : ""}
            ${Number(invoice.igstRate) ? `<tr class="invoice-summary-row tax-line"><td></td><td colspan="4"></td><td class="right bold">IGST @ ${invoice.igstRate}%</td><td class="right">${formatMoney(totals.igst)}</td></tr>` : ""}
        `
        : "";
    const sellerContent = `
        <div class="seller-block seller-block-${profile.key}">
            <div class="seller-logo ${profile.logoClass}"><img src="${profile.logoPath}" alt="${escapeHtml(profile.displayName)} Logo"></div>
            <div>
                <div class="bold">${escapeHtml(formattedProfileName(invoice))}</div>
                <div>${escapeHtml(invoice.companyAddress).replace(/\n/g, "<br>")}</div>
                ${showCompanyGst ? `<div>GSTIN/UIN: ${escapeHtml(invoice.companyGst)}</div>` : ""}
                <div>PAN: ${escapeHtml(invoice.companyPan)}</div>
                ${(profile.key === "msa" || profile.key === "tss" || profile.key === "a9") ? `<div>Tel: ${escapeHtml(profile.mobile)}</div>` : ""}
                ${(profile.key !== "msa" && profile.key !== "tss" && profile.key !== "a9" && invoice.companyMobile) ? `<div>Mobile: ${escapeHtml(invoice.companyMobile)}</div>` : ""}
                ${(profile.key !== "msa" && profile.key !== "tss" && profile.key !== "a9" && invoice.companyEmail) ? `<div>Email: ${escapeHtml(invoice.companyEmail)}</div>` : ""}
            </div>
        </div>
    `;
    const lineRows = invoice.lines.map((line, index) => `
        <tr class="invoice-item-row">
            <td class="center">${index + 1}</td>
            <td class="bold invoice-note" ${isGstInvoice ? "" : "colspan=\"2\""}>${escapeHtml(line.description).replace(/\n/g, "<br>")}</td>
            ${isGstInvoice ? `<td class="center bold">${escapeHtml(line.hsnCode)}</td>` : ""}
            <td class="center">${Number(line.numberOfPersons) || 0}</td>
            <td class="right">${formatMoney(line.ratePerMonth)}</td>
            <td class="center">${Number(line.dutyDays) || 0}</td>
            <td class="right">${formatMoney(lineAmount(line))}</td>
        </tr>
    `).join("");
    const fillerCellTemplate = isGstInvoice
        ? Array.from({ length: 7 }, () => "<td></td>").join("")
        : "<td></td><td colspan=\"2\"></td><td></td><td></td><td></td><td></td>";
    const fillerRows = Array.from({ length: Math.max(1, 4 - invoice.lines.length) }, () => `
        <tr class="invoice-spacer-row">${fillerCellTemplate}</tr>
    `).join("");
    const itemHeader = isGstInvoice
        ? `<tr class="invoice-item-head"><th class="center">S.<br>No.</th><th class="center">PARTICULARS</th><th class="center hsn-sac-head">HSN/<br>SAC</th><th class="center">NO. OF<br>PERSONS</th><th class="center">RATE<br>PER<br>MONTH</th><th class="center">NO. OF<br>DUTY</th><th class="center">AMOUNT</th></tr>`
        : `<tr class="invoice-item-head"><th class="center">S.<br>No.</th><th class="center" colspan="2">PARTICULARS</th><th class="center">NO. OF<br>PERSONS</th><th class="center">RATE<br>PER<br>MONTH</th><th class="center">NO. OF<br>DUTY</th><th class="center">AMOUNT</th></tr>`;
    const summaryRows = isGstInvoice
        ? `
                    <tr class="invoice-summary-row"><td colspan="2" class="right bold">TAXABLE AMOUNT</td><td></td><td></td><td></td><td></td><td class="right bold">${formatMoney(totals.taxable)}</td></tr>
                    ${taxRows}
                    <tr class="invoice-summary-row"><td colspan="2" class="right bold">TOTAL</td><td></td><td></td><td></td><td></td><td class="right">${formatMoney(totals.beforeRound)}</td></tr>
                    <tr class="invoice-summary-row"><td colspan="6">Rounded Off (+/-)</td><td class="right">${formatMoney(totals.roundOff)}</td></tr>
                    <tr class="invoice-summary-row"><td colspan="2" class="right bold">Total</td><td></td><td></td><td></td><td></td><td class="right bold">${formatMoney(totals.total)}</td></tr>
                    <tr><td colspan="7" class="amount-words"><div><span>Amount (in Words)</span><span class="right ee-text">E. & O.E</span></div><div>${escapeHtml(amountInWords(totals.total))}</div></td></tr>
                    <tr><td colspan="7" class="blank-row"></td></tr>
        `
        : `
                    <tr class="invoice-summary-row"><td colspan="2" class="right bold">TAXABLE AMOUNT</td><td></td><td></td><td></td><td></td><td class="right bold">${formatMoney(totals.taxable)}</td></tr>
                    <tr class="invoice-summary-row"><td colspan="6">Rounded Off (+/-)</td><td class="right">${formatMoney(totals.roundOff)}</td></tr>
                    <tr class="invoice-summary-row"><td colspan="2" class="right bold">Total</td><td></td><td></td><td></td><td></td><td class="right bold">${formatMoney(totals.total)}</td></tr>
                    <tr><td colspan="7" class="amount-words"><div><span>Amount (in Words)</span><span class="right ee-text">E. & O.E</span></div><div>${escapeHtml(amountInWords(totals.total))}</div></td></tr>
                    <tr><td colspan="7" class="blank-row"></td></tr>
        `;
    const footerBlock = isGstInvoice
        ? `
                    <tr>
                        <td colspan="4" class="bank-block">
                            <div class="bold underline">Bank Details:</div>
                            <div>Bank Name &amp; Branch: ${escapeHtml(invoice.bankName)}</div>
                            <div>Account number : ${escapeHtml(invoice.bankAccount)}</div>
                            <div>IFSC Number : ${escapeHtml(invoice.bankIfsc)}</div>
                            <div>MICR Number : ${escapeHtml(invoice.bankMicr)}</div>
                            <div class="bold underline">Declaration</div>
                            <div>${escapeHtml(invoice.declaration).replace(/\n/g, "<br>")}</div>
                        </td>
                        <td colspan="3" class="signature-block"><div class="bold center">for ${escapeHtml(profile.signatureName)}</div><div class="signature-space"></div><div class="center bold">Authorized Signatory</div></td>
                    </tr>
        `
        : `
                    <tr>
                        <td colspan="3" class="bank-block">
                            <div class="bold underline">Declaration</div>
                            <div>${escapeHtml(invoice.declaration).replace(/\n/g, "<br>")}</div>
                        </td>
                        <td colspan="4" class="signature-block"><div class="bold center">for ${escapeHtml(profile.signatureName)}</div><div class="signature-space"></div><div class="center bold">Authorized Signatory</div></td>
                    </tr>
        `;
    const buyerOrderDate = invoice.buyerOrderDate ? formatDate(invoice.buyerOrderDate) : "";
    const invoiceHeaderRows = isGstInvoice
        ? `
                    <tr class="invoice-top-row">
                        <td colspan="2">
                            ${sellerContent}
                        </td>
                        <td class="bold">Invoice No:</td>
                        <td>${escapeHtml(invoice.invoiceNumber)}</td>
                        <td class="bold">Dated:</td>
                        <td colspan="2" class="center bold">${formatDate(invoice.invoiceDate)}</td>
                    </tr>
                    <tr>
                        <td colspan="2" rowspan="3">
                            <div class="bold">BILL TO</div>
                            <div class="bold">${escapeHtml(invoice.clientName)}</div>
                            <div>${escapeHtml(invoice.clientAddress).replace(/\n/g, "<br>")}</div>
                            ${showClientGst && invoice.clientGst ? `<div>GSTIN/UIN: ${escapeHtml(invoice.clientGst)}</div>` : ""}
                        </td>
                        <td colspan="5" rowspan="2" class="buyer-order-cell">
                            <div class="bold">Buyer's Order No.</div>
                            <div>${escapeHtml(invoice.buyerOrderNumber).replace(/\n/g, "<br>")}</div>
                            ${buyerOrderDate ? `<div class="buyer-order-date"><span class="bold">Dated</span> ${escapeHtml(buyerOrderDate)}</div>` : ""}
                        </td>
                    </tr>
                    <tr class="buyer-order-extent"></tr>
                    <tr><td colspan="5" class="bill-period-cell"><span class="bold">BILL PERIOD</span><span>:</span><span class="bold">${billPeriodDisplay(invoice.billStart, invoice.billEnd)}</span></td></tr>
        `
        : `
                    <tr class="invoice-top-row manual-top-row">
                        <td colspan="3">
                            ${sellerContent}
                        </td>
                        <td class="bold manual-invoice-no-label">Invoice<br>No:</td>
                        <td class="manual-invoice-no-value">${escapeHtml(invoice.invoiceNumber)}</td>
                        <td class="bold manual-date-label">Dated:</td>
                        <td class="center bold manual-date-value">${formatDate(invoice.invoiceDate)}</td>
                    </tr>
                    <tr>
                        <td colspan="3" rowspan="3" class="manual-bill-to-cell">
                            <div class="bold">BILL TO</div>
                            <div class="bold">${escapeHtml(invoice.clientName)}</div>
                            <div>${escapeHtml(invoice.clientAddress).replace(/\n/g, "<br>")}</div>
                            ${showClientGst && invoice.clientGst ? `<div>GSTIN/UIN: ${escapeHtml(invoice.clientGst)}</div>` : ""}
                        </td>
                        <td colspan="4" rowspan="2" class="buyer-order-cell">
                            <div class="bold">Buyer's Order No.</div>
                            <div>${escapeHtml(invoice.buyerOrderNumber).replace(/\n/g, "<br>")}</div>
                            ${buyerOrderDate ? `<div class="buyer-order-date"><span class="bold">Dated</span> ${escapeHtml(buyerOrderDate)}</div>` : ""}
                        </td>
                    </tr>
                    <tr class="buyer-order-extent"></tr>
                    <tr><td colspan="4" class="bill-period-cell manual-bill-period-cell"><span class="bold">BILL PERIOD</span><span>:</span><span class="bold">${billPeriodDisplay(invoice.billStart, invoice.billEnd)}</span></td></tr>
        `;

    els.selectedNo.textContent = invoice.invoiceNumber;
    els.selectedMeta.textContent = `${invoice.invoiceType === "gst" ? "GST Invoice" : "Manual Invoice"} - ${billPeriodDisplay(invoice.billStart, invoice.billEnd)} - ${invoice.status}`;
    els.preview.innerHTML = `
        <div class="invoice-page gst-invoice-page ${profile.key}-invoice-page" id="invoicePage">
            <div class="invoice-shell">
                <table class="invoice-table">
                    ${tableColgroup}
                    ${invoiceHeaderRows}
                    ${itemHeader}
                    ${lineRows}
                    ${fillerRows}
                    ${summaryRows}
                    ${footerBlock}
                </table>
                <div class="invoice-footer-note">SUBJECT TO CHENNAI JURISDICTION</div>
                <div class="invoice-footer-note">This is a Computer Generated Invoice</div>
            </div>
        </div>
    `;
    applyPrintOrientation(invoice);
}

function renderManualPreview(invoice, totals) {
    const gross = totals.taxable;
    const lineRows = invoice.lines.map((line, index) => `
        <tr>
            <td class="center">${index + 1}</td>
            <td>${escapeHtml(line.description).replace(/\n/g, "<br>")}</td>
            <td class="center">${Number(line.numberOfPersons) || 0}</td>
            <td class="center">NOS</td>
            <td class="right">${formatMoney(line.ratePerMonth)}</td>
            <td class="right">${formatMoney(lineAmount(line))}</td>
        </tr>
    `).join("");

    els.selectedNo.textContent = invoice.invoiceNumber;
    els.selectedMeta.textContent = `Manual Invoice - ${billPeriodDisplay(invoice.billStart, invoice.billEnd)} - ${invoice.status}`;
    els.preview.innerHTML = `
        <div class="invoice-page manual-invoice-page kdl-manual-page" id="invoicePage">
            <header class="kdl-brand">
                <img src="${kdlLogoPath}" alt="KDL E-STORE">
            </header>
            <div class="kdl-title">MANUAL INVOICE</div>
            <div class="invoice-shell">
                <table class="kdl-meta-table">
                    <tr>
                        <th>Invoice No</th>
                        <td>${escapeHtml(invoice.invoiceNumber)}</td>
                        <th>Invoice Date</th>
                        <td>${formatDate(invoice.invoiceDate)}</td>
                    </tr>
                    <tr>
                        <th>PO No</th>
                        <td>${escapeHtml(invoice.buyerOrderNumber).replace(/\n/g, "<br>")}</td>
                        <th>PO Date</th>
                        <td></td>
                    </tr>
                </table>
                <div class="kdl-two-col">
                    <div class="kdl-cell kdl-block kdl-tall">
                        <strong>Bill To</strong>
                        <p><strong>Customer Code :</strong></p>
                        <p><strong>${escapeHtml(invoice.clientName)}</strong></p>
                        <p>${escapeHtml(invoice.clientAddress).replace(/\n/g, "<br>")}</p>
                        <p>GSTIN : ${escapeHtml(invoice.clientGst)}</p>
                    </div>
                    <div class="kdl-cell kdl-block kdl-tall">
                        <strong>From</strong>
                        <p><strong>KDL E-STORE</strong></p>
                        <p>First floor, New No.20/Old.no.59, Chella Pillaiyar Koil Street,</p>
                        <p>Royapettah Chennai - 600014</p>
                        <p>Mobile : 9884099636 <span class="right">Phone No : 04448518966</span></p>
                        <p><strong>State</strong> : Tamil Nadu GSTIN : 33BXLPK7616R1ZQ</p>
                        <p><strong>Email Id</strong> : sales@kdlestore.com</p>
                    </div>
                </div>
                <div class="kdl-two-col">
                    <div class="kdl-cell kdl-block">
                        <strong>Ship To</strong>
                        <p><strong>${escapeHtml(invoice.clientName)}</strong></p>
                        <p>${escapeHtml(invoice.clientAddress).replace(/\n/g, "<br>")}</p>
                    </div>
                    <div class="kdl-cell kdl-block">
                        <p><strong>LUT ARN</strong> : AD330325159036A</p>
                        <p><strong>PAN No</strong> : BXLPK7616R</p>
                        <p>Bank Name : The South Indian Bank Limited</p>
                        <p>A/C No : 0229073000001698</p>
                        <p>IFS Code : SIBL0000229 <span>Branch : Woods Road</span></p>
                    </div>
                </div>
                <div class="kdl-two-col">
                    <div class="kdl-cell kdl-small">
                        <p><strong>Paymode</strong> : Credit</p>
                        <p><strong>Remarks</strong> : ${escapeHtml(invoice.placeOfSupply)}</p>
                    </div>
                    <div class="kdl-cell kdl-small">
                        <p><strong>Dept</strong> :</p>
                        <p><strong>Prepared By</strong> : 1014</p>
                    </div>
                </div>
                <table class="kdl-table kdl-items">
                    <thead>
                        <tr>
                            <th>Sl No</th>
                            <th>Description of Goods</th>
                            <th>Qty</th>
                            <th>Unit</th>
                            <th>Rate</th>
                            <th>Amount</th>
                        </tr>
                    </thead>
                    <tbody>
                    ${lineRows}
                        <tr class="kdl-filler"><td></td><td></td><td></td><td></td><td></td><td></td></tr>
                    </tbody>
                    <tfoot>
                        <tr>
                            <td colspan="2"></td>
                            <td class="center">${invoice.lines.reduce((sum, line) => sum + (Number(line.numberOfPersons) || 0), 0)}</td>
                            <td colspan="3"></td>
                        </tr>
                    </tfoot>
                </table>
                <div class="kdl-summary">
                    <div class="kdl-terms">
                        <strong>Terms and Conditions:</strong>
                        <p>Goods are delivered against your order(Mail/Phone),Check the goods carefully and signed all the copies.</p>
                        <p>Goods Receiver Mention Designation/Name/Employee ID,Complaints will be Entertained if the goods are received within 24hrs of delivery.</p>
                        <p>If found any correction in the bill to be informed before 5th of every month,After 5th correction not acceptable</p>
                        <p>Interest will be charged @ 24% per annum,If Payment not made with in 30 Days.</p>
                    </div>
                    <table class="kdl-totals">
                        <tr><th>Gross Amount</th><td>${formatMoney(gross)}</td></tr>
                        <tr><th>Discount Amount</th><td>0.00</td></tr>
                        <tr><th>Non Taxable Amount</th><td>0.00</td></tr>
                        <tr><th>Service Amount</th><td>${formatMoney(gross)}</td></tr>
                        <tr><th>Net Amount (INR)</th><td>${formatMoney(totals.total)}</td></tr>
                    </table>
                </div>
                <div class="kdl-amount-words">
                    <strong>Amount In Words :</strong>
                    <span>${escapeHtml(amountInWords(totals.total))}.</span>
                </div>
                <footer class="kdl-footer">
                    <div>
                        <p>Receiver's Signature &amp; Seal</p>
                        <p><strong>Due Date:</strong> ${formatDate(invoice.billEnd)}</p>
                    </div>
                    <div class="kdl-sign">
                        <p><strong>For&nbsp;&nbsp; KDL E-STORE</strong></p>
                        <p>Authorized Signatory</p>
                    </div>
                </footer>
            </div>
            <p class="kdl-page-count">Page 1 of 1</p>
        </div>
    `;
}

function render() {
    renderList();
    renderPreview();
}

function fillSelect(select, rows, value, labelKey = "name") {
    select.innerHTML = rows.map((row) => `<option value="${escapeHtml(row.id)}">${escapeHtml(row[labelKey])}</option>`).join("");
    select.value = String(value);
    if (select.value !== String(value) && rows.length) {
        select.value = String(rows[0].id);
    }
}

function syncEditorClientSelect(invoice) {
    const companyId = document.getElementById("editCompany").value || invoice.companyId;
    const clients = data.clients.filter((client) => String(client.companyId) === String(companyId));
    fillSelect(document.getElementById("editClient"), clients.length ? clients : data.clients, invoice.clientId);
}

function syncEditorSiteSelect(invoice) {
    const companyId = document.getElementById("editCompany").value || invoice.companyId;
    const clientId = document.getElementById("editClient").value || invoice.clientId;
    const sites = data.sites.filter((site) => String(site.companyId) === String(companyId) && String(site.clientId) === String(clientId));
    fillSelect(document.getElementById("editSite"), sites.length ? sites : data.sites, invoice.siteId);
}

function syncEditorDependentSelects(invoice) {
    syncEditorClientSelect(invoice);
    syncEditorSiteSelect(invoice);
}

function fillMasterDataFields() {
    const company = byId(data.companies, document.getElementById("editCompany").value) || firstCompany();
    const client = byId(data.clients, document.getElementById("editClient").value) || firstClient(company.id);
    const site = byId(data.sites, document.getElementById("editSite").value) || firstSite(company.id, client.id);
    const profile = companyProfile(company);
    const invoiceType = document.getElementById("editInvoiceType").value;
    document.getElementById("editCompanyName").value = profile.displayName;
    document.getElementById("editCompanyAddress").value = profile.address;
    document.getElementById("editCompanyGst").value = profile.gstNumber;
    document.getElementById("editCompanyPan").value = profile.panNumber;
    document.getElementById("editCompanyMobile").value = profile.mobile;
    document.getElementById("editCompanyEmail").value = profile.email;
    document.getElementById("editBankName").value = profile.bank.bankName;
    document.getElementById("editBankAccount").value = profile.bank.accountNumber;
    document.getElementById("editBankIfsc").value = profile.bank.ifscNumber;
    document.getElementById("editBankMicr").value = profile.bank.micrNumber;
    document.getElementById("editClientName").value = client.name || "";
    document.getElementById("editClientAddress").value = site.address || client.address || "";
    document.getElementById("editClientGst").value = invoiceType === "gst" ? client.gstNumber || "" : "";
    document.getElementById("editShowCompanyGst").checked = invoiceType === "gst";
    document.getElementById("editShowClientGst").checked = invoiceType === "gst";
}

function fillEditorBankDefaults(profile) {
    document.getElementById("editBankName").value = profile.bank.bankName;
    document.getElementById("editBankAccount").value = profile.bank.accountNumber;
    document.getElementById("editBankIfsc").value = profile.bank.ifscNumber;
    document.getElementById("editBankMicr").value = profile.bank.micrNumber;
}

function fillSellerDefaults(profile) {
    document.getElementById("editCompanyName").value = profile.displayName;
    document.getElementById("editCompanyAddress").value = profile.address;
    document.getElementById("editCompanyGst").value = profile.gstNumber;
    document.getElementById("editCompanyPan").value = profile.panNumber;
    document.getElementById("editCompanyMobile").value = profile.mobile;
    document.getElementById("editCompanyEmail").value = profile.email;
    fillEditorBankDefaults(profile);
}

function openEditor() {
    if (!selectedInvoice()) createInvoice("gst", null, els.month.value || currentMonth(), false);
    const invoice = selectedInvoice();
    if (!invoice) return;
    editingId = invoice.id;
    fillSelect(document.getElementById("editCompany"), data.companies, invoice.companyId);
    syncEditorDependentSelects(invoice);
    document.getElementById("editInvoiceNumber").value = invoice.invoiceNumber;
    document.getElementById("editInvoiceType").value = invoice.invoiceType;
    document.getElementById("editInvoiceDate").value = invoice.invoiceDate;
    document.getElementById("editBillMonth").value = invoice.billMonth;
    document.getElementById("editBillStart").value = invoice.billStart;
    document.getElementById("editBillEnd").value = invoice.billEnd;
    document.getElementById("editPlaceOfSupply").value = invoice.placeOfSupply;
    document.getElementById("editBuyerOrder").value = invoice.buyerOrderNumber;
    document.getElementById("editBuyerOrderDate").value = invoice.buyerOrderDate || "";
    document.getElementById("editStatus").value = invoice.status;
    document.getElementById("editCompanyName").value = invoice.companyName;
    document.getElementById("editCompanyAddress").value = invoice.companyAddress;
    document.getElementById("editCompanyGst").value = invoice.companyGst;
    document.getElementById("editShowCompanyGst").checked = Boolean(invoice.showCompanyGst);
    document.getElementById("editCompanyPan").value = invoice.companyPan;
    document.getElementById("editCompanyMobile").value = invoice.companyMobile;
    document.getElementById("editCompanyEmail").value = invoice.companyEmail;
    document.getElementById("editClientName").value = invoice.clientName;
    document.getElementById("editClientAddress").value = invoice.clientAddress;
    document.getElementById("editClientGst").value = invoice.clientGst;
    document.getElementById("editShowClientGst").checked = Boolean(invoice.showClientGst);
    document.getElementById("editCgstRate").value = invoice.cgstRate;
    document.getElementById("editSgstRate").value = invoice.sgstRate;
    document.getElementById("editIgstRate").value = invoice.igstRate;
    document.getElementById("editRoundOff").value = invoice.roundOff;
    document.getElementById("editBankName").value = invoice.bankName;
    document.getElementById("editBankAccount").value = invoice.bankAccount;
    document.getElementById("editBankIfsc").value = invoice.bankIfsc;
    document.getElementById("editBankMicr").value = invoice.bankMicr;
    document.getElementById("editDeclaration").value = invoice.declaration;
    renderLineEditor(invoice.lines);
    els.drawer.hidden = false;
}

function closeEditor() {
    els.drawer.hidden = true;
    editingId = "";
}

function renderLineEditor(lines) {
    els.lineEditor.innerHTML = "";
    lines.forEach((line) => addLine(line));
}

function addLine(line = {}) {
    const card = document.createElement("div");
    card.className = "line-card";
    card.innerHTML = `
        <div class="line-card-head"><strong>Invoice Row</strong><button type="button" class="remove-line-btn">Delete Row</button></div>
        <div class="line-grid">
            <label class="wide">Particulars<textarea class="line-description" rows="3">${escapeHtml(line.description || "")}</textarea></label>
            <label>HSN/SAC<input type="text" class="line-hsn" value="${escapeHtml(line.hsnCode || "")}"></label>
            <label>No. of Persons<input type="number" class="line-persons" min="0" step="1" value="${Number(line.numberOfPersons) || 0}"></label>
            <label>Rate per Month<input type="number" class="line-rate" min="0" step="0.01" value="${Number(line.ratePerMonth) || 0}"></label>
            <label>Rate per Day<input type="number" class="line-rate-day" min="0" step="0.01" value="${Number(line.ratePerDay) || 0}"></label>
            <label>No. of Duty<input type="number" class="line-duty" min="0" step="1" value="${Number(line.dutyDays) || 0}"></label>
            <label>Amount<input type="number" class="line-amount" min="0" step="0.01" value="${Number(line.amount) || Number(line.ratePerMonth) || 0}"></label>
        </div>
    `;
    card.querySelector(".remove-line-btn").addEventListener("click", () => card.remove());
    const rateInput = card.querySelector(".line-rate");
    const rateDayInput = card.querySelector(".line-rate-day");
    const personsInput = card.querySelector(".line-persons");
    const dutyInput = card.querySelector(".line-duty");
    const amountInput = card.querySelector(".line-amount");
    const updateAmount = () => {
        const ratePerDay = Number(rateDayInput.value) || 0;
        const dutyDays = Number(dutyInput.value) || 0;
        const persons = Number(personsInput.value) || 1;
        amountInput.value = roundMoney(ratePerDay && dutyDays ? ratePerDay * dutyDays * persons : rateInput.value).toFixed(2);
    };
    [rateInput, rateDayInput, personsInput, dutyInput].forEach((input) => input.addEventListener("input", updateAmount));
    els.lineEditor.appendChild(card);
}

function editedLines() {
    return Array.from(els.lineEditor.querySelectorAll(".line-card")).map((card) => ({
        description: card.querySelector(".line-description").value.trim(),
        hsnCode: card.querySelector(".line-hsn").value.trim(),
        numberOfPersons: Number(card.querySelector(".line-persons").value) || 0,
        ratePerMonth: Number(card.querySelector(".line-rate").value) || 0,
        ratePerDay: Number(card.querySelector(".line-rate-day").value) || 0,
        dutyDays: Number(card.querySelector(".line-duty").value) || 0,
        amount: Number(card.querySelector(".line-amount").value) || Number(card.querySelector(".line-rate").value) || 0,
    }));
}

function saveEditor(event) {
    event.preventDefault();
    const invoice = state.invoices.find((item) => item.id === editingId);
    if (!invoice) return;
    const company = byId(data.companies, document.getElementById("editCompany").value) || firstCompany();
    const client = byId(data.clients, document.getElementById("editClient").value) || firstClient(company.id);
    const site = byId(data.sites, document.getElementById("editSite").value) || firstSite(company.id, client.id);
    const billMonth = document.getElementById("editBillMonth").value || currentMonth();
    const range = monthRange(billMonth);
    const billStart = document.getElementById("editBillStart").value || range.start;
    const billEnd = document.getElementById("editBillEnd").value || range.end;
    const invoiceType = document.getElementById("editInvoiceType").value;

    Object.assign(invoice, {
        companyId: company.id,
        clientId: client.id,
        siteId: site.id,
        invoiceNumber: invoiceNumberMatchesProfile(invoice.invoiceNumber, companyProfile(company)) ? invoice.invoiceNumber : nextInvoiceNumber(invoiceType, range.invoiceDate, company),
        invoiceType,
        invoiceDate: document.getElementById("editInvoiceDate").value || range.invoiceDate,
        billMonth,
        billStart,
        billEnd,
        placeOfSupply: document.getElementById("editPlaceOfSupply").value.trim(),
        buyerOrderNumber: document.getElementById("editBuyerOrder").value.trim(),
        buyerOrderDate: document.getElementById("editBuyerOrderDate").value,
        status: document.getElementById("editStatus").value,
        companyName: document.getElementById("editCompanyName").value.trim() || company.name,
        companyAddress: document.getElementById("editCompanyAddress").value.trim() || company.address || fallbackCompany.address,
        companyGst: document.getElementById("editCompanyGst").value.trim() || company.gstNumber || fallbackCompany.gstNumber,
        showCompanyGst: invoiceType === "gst" || document.getElementById("editShowCompanyGst").checked,
        companyPan: document.getElementById("editCompanyPan").value.trim() || company.panNumber || fallbackCompany.panNumber,
        companyMobile: document.getElementById("editCompanyMobile").value.trim(),
        companyEmail: document.getElementById("editCompanyEmail").value.trim(),
        clientName: document.getElementById("editClientName").value.trim() || client.name,
        clientAddress: document.getElementById("editClientAddress").value.trim() || site.address || client.address,
        clientGst: document.getElementById("editClientGst").value.trim(),
        showClientGst: invoiceType === "gst" || document.getElementById("editShowClientGst").checked,
        siteName: site.name,
        cgstRate: invoiceType === "gst" ? Number(document.getElementById("editCgstRate").value) || 0 : 0,
        sgstRate: invoiceType === "gst" ? Number(document.getElementById("editSgstRate").value) || 0 : 0,
        igstRate: invoiceType === "gst" ? Number(document.getElementById("editIgstRate").value) || 0 : 0,
        roundOff: Number(document.getElementById("editRoundOff").value) || 0,
        bankName: document.getElementById("editBankName").value.trim(),
        bankAccount: document.getElementById("editBankAccount").value.trim(),
        bankIfsc: document.getElementById("editBankIfsc").value.trim(),
        bankMicr: document.getElementById("editBankMicr").value.trim(),
        declaration: document.getElementById("editDeclaration").value.trim(),
        remarks: "",
        lines: editedLines(),
    });

    els.month.value = billMonth;
    closeEditor();
    saveState();
    render();
}

function resetSelected() {
    const invoice = selectedInvoice();
    if (!invoice) return;
    const fresh = createResetInvoice(invoice);
    Object.assign(invoice, fresh, { id: invoice.id, invoiceNumber: invoice.invoiceNumber });
    saveState();
    openEditor();
    render();
}

function createResetInvoice(invoice) {
    const company = byId(data.companies, invoice.companyId) || firstCompany();
    const client = byId(data.clients, invoice.clientId) || firstClient(company.id);
    const site = byId(data.sites, invoice.siteId) || firstSite(company.id, client.id);
    const profile = companyProfile(company);
    const source = {
        companyId: invoice.companyId,
        clientId: invoice.clientId,
        siteId: invoice.siteId,
        lines: [{
            description: defaultLineDescription(profile, site, client),
            hsnCode: profile.hsnCode,
            numberOfPersons: 1,
            ratePerMonth: 0,
            ratePerDay: 0,
            dutyDays: 0,
            amount: 0,
        }],
    };
    const temp = [];
    const old = state.invoices;
    state.invoices = temp;
    const range = monthRange(invoice.billMonth);
    state.invoices = old;
    return {
        ...invoice,
        invoiceDate: range.invoiceDate,
        billStart: range.start,
        billEnd: range.end,
        companyName: profile.displayName,
        companyAddress: profile.address,
        companyGst: profile.gstNumber,
        showCompanyGst: invoice.invoiceType === "gst",
        companyPan: profile.panNumber,
        companyMobile: profile.mobile,
        companyEmail: profile.email,
        clientName: client.name,
        clientAddress: site.address || client.address || fallbackClient.address,
        clientGst: invoice.invoiceType === "gst" ? client.gstNumber || "" : "",
        showClientGst: invoice.invoiceType === "gst",
        siteName: site.name,
        placeOfSupply: "Tamil Nadu",
        buyerOrderNumber: "",
        buyerOrderDate: "",
        cgstRate: invoice.invoiceType === "gst" ? 9 : 0,
        sgstRate: invoice.invoiceType === "gst" ? 9 : 0,
        igstRate: 0,
        roundOff: 0,
        bankName: profile.bank.bankName,
        bankAccount: profile.bank.accountNumber,
        bankIfsc: profile.bank.ifscNumber,
        bankMicr: profile.bank.micrNumber,
        declaration: fallbackDeclaration,
        remarks: "",
        lines: source.lines,
    };
}

function duplicateSelected() {
    const invoice = selectedInvoice();
    if (!invoice) {
        createInvoice("gst");
        return;
    }
    createInvoice(invoice.invoiceType, invoice, invoice.billMonth);
}

function deleteSelected() {
    const invoice = selectedInvoice();
    if (!invoice) {
        alert("No invoice selected to delete.");
        return;
    }
    if (!confirm(`Delete invoice ${invoice.invoiceNumber}?`)) return;
    state.invoices = state.invoices.filter((item) => item.id !== invoice.id);
    selectedId = state.invoices[0]?.id || "";
    saveState();
    render();
}

async function downloadPdf() {
    if (!selectedInvoice()) createInvoice("gst", null, els.month.value || currentMonth(), false);
    const invoice = selectedInvoice();
    const page = document.getElementById("invoicePage");
    if (!invoice || !page) return;
    applyPrintOrientation(invoice);
    const profile = companyProfile(invoice);
    const topMarginMm = (profile.key === "tss" || profile.key === "a9") ? 50.8 : 63.5;
    if (typeof html2pdf === "undefined") {
        window.print();
        return;
    }
    await html2pdf()
        .set({
            margin: [topMarginMm, 0, 0, 0],
            filename: `${invoice.invoiceNumber.replace(/[\\/:*?"<>|]/g, "-")}.pdf`,
            image: { type: "jpeg", quality: 0.98 },
            html2canvas: { scale: 2, useCORS: true, backgroundColor: "#ffffff", windowWidth: page.scrollWidth, windowHeight: page.scrollHeight },
            jsPDF: { unit: "mm", format: "a4", orientation: "portrait" },
            pagebreak: { mode: ["avoid-all", "css", "legacy"] },
        })
        .from(page)
        .save();
}

function applyPrintOrientation(invoice = selectedInvoice()) {
    const orientation = "portrait";
    const profile = companyProfile(invoice || {});
    const topMargin = (profile.key === "tss" || profile.key === "a9") ? "2in" : "2.5in";
    document.body.classList.add("print-portrait");
    let style = document.getElementById("dynamicPrintPageStyle");
    if (!style) {
        style = document.createElement("style");
        style.id = "dynamicPrintPageStyle";
        document.head.appendChild(style);
    }
    style.textContent = `@media print { @page { size: A4 ${orientation}; margin: ${topMargin} 0 0 0; } }`;
}

els.month.value = currentMonth();
if (selectedId && !state.invoices.some((invoice) => invoice.id === selectedId)) selectedId = "";
if (!selectedId && state.invoices.length) selectedId = state.invoices[0].id;
const initialInvoice = selectedInvoice();
if (initialInvoice?.billMonth) els.month.value = initialInvoice.billMonth;
els.generate.addEventListener("click", () => {
    document.getElementById("invoiceChoiceCard").scrollIntoView({ behavior: "smooth", block: "center" });
    els.gst.focus();
});
els.gst.addEventListener("click", () => createInvoice("gst"));
els.manual.addEventListener("click", () => createInvoice("manual", null, els.month.value || currentMonth(), true));
if (els.copyPrevious) els.copyPrevious.addEventListener("click", copyPreviousMonth);
els.list.addEventListener("click", (event) => {
    const item = event.target.closest(".invoice-list-item");
    if (!item) return;
    selectedId = item.dataset.id;
    saveState();
    render();
});
els.month.addEventListener("change", render);
els.edit.addEventListener("click", openEditor);
els.delete.addEventListener("click", deleteSelected);
els.download.addEventListener("click", downloadPdf);
els.print.addEventListener("click", async () => {
    if (!selectedInvoice()) createInvoice("gst", null, els.month.value || currentMonth(), false);
    applyPrintOrientation(selectedInvoice());
    window.print();
});
els.closeEdit.addEventListener("click", closeEditor);
els.cancelEdit.addEventListener("click", closeEditor);
els.reset.addEventListener("click", resetSelected);
els.addLine.addEventListener("click", () => addLine());
els.form.addEventListener("submit", saveEditor);
document.getElementById("editCompany").addEventListener("change", () => {
    syncEditorClientSelect(selectedInvoice());
    syncEditorSiteSelect(selectedInvoice());
    fillMasterDataFields();
});
document.getElementById("editClient").addEventListener("change", () => {
    syncEditorSiteSelect(selectedInvoice());
    fillMasterDataFields();
});
document.getElementById("editSite").addEventListener("change", fillMasterDataFields);
document.getElementById("editInvoiceType").addEventListener("change", (event) => {
    const isGst = event.target.value === "gst";
    document.getElementById("editShowCompanyGst").checked = isGst;
    document.getElementById("editShowClientGst").checked = isGst;
    if (!isGst) document.getElementById("editClientGst").value = "";
});
document.getElementById("editCompanyName").addEventListener("change", (event) => {
    const profile = companyProfile({ name: event.target.value });
    fillSellerDefaults(profile);
});
document.getElementById("editBillMonth").addEventListener("change", (event) => {
    if (!event.target.value) return;
    const range = monthRange(event.target.value);
    document.getElementById("editBillStart").value = range.start;
    document.getElementById("editBillEnd").value = range.end;
    document.getElementById("editInvoiceDate").value = range.invoiceDate;
});

render();
if (shouldOpenEditor && selectedInvoice()) openEditor();
