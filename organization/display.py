from collections import Counter


DEFAULT_BRANCH_NAMES = ('Chennai', 'Pondicherry')


def clean_site_name(site):
    name = (getattr(site, 'name', '') or '').strip()
    client_name = (getattr(getattr(site, 'client', None), 'name', '') or '').strip()
    if name and client_name and name.lower() == client_name.lower():
        return name
    if name:
        return name
    return client_name or str(site)


def site_display_name(site, include_company_for_duplicates=True):
    name = clean_site_name(site)
    if include_company_for_duplicates:
        company_code = (getattr(getattr(site, 'company', None), 'code', '') or '').strip()
        if company_code:
            return f'{company_code}/{name}'
    return name


def client_display_name(client, include_company_for_duplicates=True):
    name = (getattr(client, 'name', '') or '').strip() or str(client)
    if include_company_for_duplicates:
        company_code = (getattr(getattr(client, 'company', None), 'code', '') or '').strip()
        if company_code:
            return f'{company_code}/{name}'
    return name


def branch_display_name(branch):
    return getattr(branch, 'display_name', str(branch))


def duplicate_names(items, name_getter):
    names = [name_getter(item).strip().casefold() for item in items]
    return {name for name, count in Counter(names).items() if name and count > 1}


def unique_display_options(items, name_getter, value_getter=None):
    value_getter = value_getter or (lambda item: item.pk)
    seen = set()
    options = []
    for item in items:
        label = name_getter(item).strip()
        key = label.casefold()
        if not key or key in seen:
            continue
        seen.add(key)
        options.append((value_getter(item), label))
    return options


def unique_site_ids(sites):
    seen = set()
    ids = []
    for site in sites:
        label = site_display_name(site).casefold()
        if label in seen:
            continue
        seen.add(label)
        ids.append(site.pk)
    return ids
