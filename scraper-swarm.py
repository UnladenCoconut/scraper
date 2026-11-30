#!/usr/bin/env python3 

from io import TextIOWrapper
from tqdm import tqdm
import urllib.parse
import urllib.request

from lxml import etree,html
import urllib
from urllib.parse import urlparse, ParseResult, unquote
import os 
import shutil

from itertools import chain
from pypdf import PdfReader

from typing import Final, cast

# robots.txt -> YOAST SEO section: https://www.swarmcollective.org//sitemap_index.xml

POSTS_SITEMAP: Final[str] = 'https://www.swarmcollective.org/post-sitemap.xml'

XMLNS: Final[str] = 'http://www.sitemaps.org/schemas/sitemap/0.9'

#use a user agent string in requests when fetching pages to avoid being rate limited

USER_AGENT = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }

TIMEOUT = 5.0 #seconds

DATA_DIR = 'data-swarm'

def sitemap_urls(url: str) -> list[ParseResult]:
    request = urllib.request.Request(url,headers=USER_AGENT)
    response = urllib.request.urlopen(request,timeout=TIMEOUT).read()

    xml: etree._Element = etree.fromstring(response)
    urls = xml.findall(f'.//{{{XMLNS}}}url/{{{XMLNS}}}loc')
    return cast(list[ParseResult],[urlparse(x.text) for x in urls])

def extract_text(e: html.HtmlElement, f: TextIOWrapper):
    if e.text and len(e.text.strip()) != 0:
        f.write(e.text)
    for child in e:
        extract_text(child,f)
    if e.tail and len(e.tail.strip()) != 0:
        f.write(e.tail)
    if e.tag in ['p','h1','h2','h3','h4','h5','h6']:
        f.write('\n') 
    else:
        pass
        #f.write(' ') #sometimes will strip needed whitespace, so maybe dont strip?

def main():

    #urls = dict() #key: name / root folder. use value.path as file name (replace / with -)

    post_urls = sitemap_urls(POSTS_SITEMAP)
     

    #count items for progress
    count = len(post_urls)
    progress = tqdm(range(count))

    if os.path.exists(DATA_DIR):
        shutil.rmtree(DATA_DIR)

    os.makedirs(os.path.join(DATA_DIR,'posts'),exist_ok=True)
    os.makedirs(os.path.join(DATA_DIR,'downloads'),exist_ok=True)
    os.makedirs(os.path.join(DATA_DIR,'downloads','text'),exist_ok=True)

    url: ParseResult
    for url in post_urls:
        progress.update()
        progress.refresh()

        request = urllib.request.Request(url.geturl(),headers=USER_AGENT)
        response = urllib.request.urlopen(request,timeout=TIMEOUT).read()
        page_html: html.HtmlElement = html.fromstring(response)

        html_titles: list[html.HtmlElement] = page_html.find_class('cs-entry__title')
        if len(html_titles) != 1:
            print(" title elements on page !=1.")
            title = ''
        else:
            html_title: html.HtmlElement = html_titles[0]
            title: str = cast(html.HtmlElement,html_title.find('span')).text_content()

        html_content_elements: list[html.HtmlElement] = page_html.find_class('entry-content')
        if len(html_content_elements) != 1:
            raise RuntimeError("'entry-content' elements on page !=1.")
        html_content: html.HtmlElement = html_content_elements[0]
            

        wrote_page_url = False
        for a in page_html.xpath('//a[contains(@class, "wp-block-file__button")][@download]'):
            download_url: str = a.get("href")
            download_filename = unquote(os.path.basename(urlparse(download_url).path))
            download_filepath = os.path.join(DATA_DIR,'downloads',download_filename)

            request = urllib.request.Request(download_url, headers=USER_AGENT)
            data = urllib.request.urlopen(request, timeout=TIMEOUT).read()
            with open(download_filepath, "wb") as f:
                f.write(data)

            with open(os.path.join(DATA_DIR,'download_map.log'),'+a') as f:
                if not wrote_page_url:
                    f.write(url.geturl()+'\n')
                    wrote_page_url = True
                f.write('\t' + download_filename + '\n')

            print("saved", download_filename)

            #extract text
            print(f"extract text from '{download_filepath}'")
            os.makedirs(os.path.join(DATA_DIR,'downloads'),exist_ok=True)
            reader = PdfReader(download_filepath)

            reader = PdfReader(download_filepath)
            text = "\n".join(page.extract_text() for page in reader.pages)
            with open(os.path.join(DATA_DIR,'downloads','text',download_filename + '.txt'),'w') as f:
                f.write(text)


        tqdm.write(f'{url.geturl()}')
        tqdm.write(f'\ttitle: {title}')
        file_name = urllib.parse.unquote(url.path.strip('/')).replace('/','-')
        file_path = os.path.join(DATA_DIR,'posts',file_name+'.txt')
        tqdm.write(f'\tsave to "{file_path}"')

        
        for e in chain(
            html_content.find_class('sharedaddy'), #drop 'share this' or 'like this' elements
            html_content.find_class('robots-nocontent') # remove e.g. 'sharing' section or anythintg else as a catch all
        ):
            e.drop_tree()

        with open(os.path.join(DATA_DIR,'posts_map.log'),'+a') as f:
            f.write(url.geturl()+'\n')
            f.write('\t' + file_name + '\n')

        with open(file_path,'w') as f:
            #f.write(url.geturl()  +'\n')
            f.write(title + '\n\n')

            extract_text(html_content,f) 


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('(User quit)')
