/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements. See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership. The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License. You may obtain a copy of the License at
 *
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied. See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
package org.apache.fineract.infrastructure.core.config;

import static org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.PASSWORD;
import static org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.SELF_SERVICE_USER;
import static org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.STAFF_USER;
import static org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.TENANT_HEADER;
import static org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.VALID_TOKEN_PREFIX;
import static org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.filterTypes;
import static org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.request;
import static org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.send;
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.util.List;
import org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.EnforcedTwoFactor;
import org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.Exchange;
import org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.NoTwoFactor;
import org.apache.fineract.infrastructure.instancemode.filter.FineractInstanceModeApiFilter;
import org.apache.fineract.infrastructure.security.domain.TFAccessToken;
import org.apache.fineract.infrastructure.security.filter.InsecureTwoFactorAuthenticationFilter;
import org.apache.fineract.infrastructure.security.filter.TenantAwareBasicAuthenticationFilter;
import org.apache.fineract.infrastructure.security.service.TwoFactorService;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.authentication.www.BasicAuthenticationFilter;
import org.springframework.security.web.context.SecurityContextHolderFilter;
import org.springframework.security.web.transport.HttpsRedirectFilter;
import org.springframework.web.context.support.AnnotationConfigWebApplicationContext;

/**
 * The filter chain of {@link SecurityConfig}, the HTTP Basic mode.
 */
class SecurityConfigTest {

    private static final String BASIC_MODE = "fineract.security.basicauth.enabled=true";

    private static AnnotationConfigWebApplicationContext context;

    @BeforeAll
    static void startContext() {
        context = SecurityConfigTestSupport.start(NoTwoFactor.class, BASIC_MODE);
    }

    @AfterAll
    static void closeContext() {
        context.close();
    }

    private static MockHttpServletRequest withBasic(MockHttpServletRequest request, String username, String password) {
        HttpHeaders headers = new HttpHeaders();
        headers.setBasicAuth(username, password);
        request.addHeader(HttpHeaders.AUTHORIZATION, headers.getFirst(HttpHeaders.AUTHORIZATION));
        return request;
    }

    @Test
    void onlyTheBasicConfigurationIsActive() {
        assertThat(context.getBeanNamesForType(SecurityConfig.class)).hasSize(1);
        assertThat(context.getBeanNamesForType(OAuth2SecurityConfig.class)).isEmpty();
    }

    @Test
    void tenantFilterRunsRightAfterTheSecurityContextAndTwoFactorRightAfterAuthentication() {
        List<Class<?>> filters = filterTypes(context);
        int securityContext = filters.indexOf(SecurityContextHolderFilter.class);

        assertThat(securityContext).isNotNegative();
        assertThat(filters.subList(securityContext, securityContext + 3)).containsExactly(SecurityContextHolderFilter.class,
                FineractInstanceModeApiFilter.class, TenantAwareBasicAuthenticationFilter.class);
        int basic = filters.indexOf(BasicAuthenticationFilter.class);
        assertThat(basic).isGreaterThan(securityContext + 2);
        assertThat(filters.get(basic + 1)).isEqualTo(InsecureTwoFactorAuthenticationFilter.class);
        assertThat(filters).doesNotContain(HttpsRedirectFilter.class);
    }

    @Test
    void requestWithoutCredentialsIsChallenged() throws Exception {
        Exchange exchange = send(context, request("GET", "/clients"));

        assertThat(exchange.status()).isEqualTo(401);
        assertThat(exchange.response().getHeader(HttpHeaders.WWW_AUTHENTICATE)).isEqualTo("Basic realm=\"Fineract Platform API\"");
        assertThat(exchange.reachedResource()).isFalse();
    }

    @Test
    void validCredentialsReachTheApi() throws Exception {
        Exchange exchange = send(context, withBasic(request("GET", "/clients"), STAFF_USER, PASSWORD));

        assertThat(exchange.status()).isEqualTo(200);
        assertThat(exchange.reachedResource()).isTrue();
    }

    @Test
    void wrongPasswordIsRejected() throws Exception {
        Exchange exchange = send(context, withBasic(request("GET", "/clients"), STAFF_USER, "wrong"));

        assertThat(exchange.status()).isEqualTo(401);
        assertThat(exchange.reachedResource()).isFalse();
    }

    @Test
    void bearerTokenIsNotAccepted() throws Exception {
        MockHttpServletRequest request = request("GET", "/clients");
        request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer " + VALID_TOKEN_PREFIX + STAFF_USER);

        Exchange exchange = send(context, request);

        assertThat(exchange.status()).isEqualTo(401);
        assertThat(exchange.reachedResource()).isFalse();
    }

    @Test
    void loginAndPreflightNeedNoCredentials() throws Exception {
        assertThat(send(context, request("POST", "/authentication")).reachedResource()).isTrue();
        assertThat(send(context, request("POST", "/self/authentication")).reachedResource()).isTrue();
        assertThat(send(context, request("POST", "/self/registration")).reachedResource()).isTrue();
        assertThat(send(context, request("OPTIONS", "/clients")).reachedResource()).isTrue();
    }

    @Test
    void missingOrUnknownTenantIsRejectedBeforeCredentialsAreChecked() throws Exception {
        MockHttpServletRequest noTenant = withBasic(request("GET", "/clients"), STAFF_USER, "wrong");
        noTenant.removeHeader(TENANT_HEADER);
        MockHttpServletRequest unknownTenant = withBasic(request("GET", "/clients"), STAFF_USER, "wrong");
        unknownTenant.removeHeader(TENANT_HEADER);
        unknownTenant.addHeader(TENANT_HEADER, "unknown");

        assertThat(send(context, noTenant).status()).isEqualTo(400);
        assertThat(send(context, unknownTenant).status()).isEqualTo(400);
    }

    @Test
    void selfServiceUserCannotReachStaffEndpoints() throws Exception {
        Exchange get = send(context, withBasic(request("GET", "/clients"), SELF_SERVICE_USER, PASSWORD));
        Exchange post = send(context, withBasic(request("POST", "/clients"), SELF_SERVICE_USER, PASSWORD));

        assertThat(get.status()).isEqualTo(401);
        assertThat(get.reachedResource()).isFalse();
        assertThat(post.status()).isEqualTo(401);
        assertThat(post.reachedResource()).isFalse();
    }

    @Test
    void selfServiceUserReachesSelfServiceEndpoints() throws Exception {
        Exchange exchange = send(context, withBasic(request("GET", "/self/clients"), SELF_SERVICE_USER, PASSWORD));

        assertThat(exchange.status()).isEqualTo(200);
        assertThat(exchange.reachedResource()).isTrue();
    }

    @Test
    void staffUserCannotReachSelfServiceEndpoints() throws Exception {
        Exchange exchange = send(context, withBasic(request("GET", "/self/clients"), STAFF_USER, PASSWORD));

        assertThat(exchange.status()).isEqualTo(401);
        assertThat(exchange.reachedResource()).isFalse();
    }

    @Test
    void twoFactorTokenIsRequiredWhenTwoFactorIsEnabled() throws Exception {
        try (AnnotationConfigWebApplicationContext twoFactor = SecurityConfigTestSupport.start(EnforcedTwoFactor.class, BASIC_MODE)) {
            TFAccessToken validToken = mock(TFAccessToken.class);
            when(validToken.isValid()).thenReturn(true);
            when(twoFactor.getBean(TwoFactorService.class).fetchAccessTokenForUser(any(), eq("valid"))).thenReturn(validToken);

            Exchange withoutToken = send(twoFactor, withBasic(request("GET", "/clients"), STAFF_USER, PASSWORD));
            Exchange requestToken = send(twoFactor, withBasic(request("POST", "/twofactor"), STAFF_USER, PASSWORD));
            MockHttpServletRequest invalid = withBasic(request("GET", "/clients"), STAFF_USER, PASSWORD);
            invalid.addHeader("Fineract-Platform-TFA-Token", "invalid");
            MockHttpServletRequest valid = withBasic(request("GET", "/clients"), STAFF_USER, PASSWORD);
            valid.addHeader("Fineract-Platform-TFA-Token", "valid");

            assertThat(withoutToken.status()).isEqualTo(403);
            assertThat(withoutToken.reachedResource()).isFalse();
            assertThat(requestToken.reachedResource()).isTrue();
            assertThat(send(twoFactor, invalid).status()).isEqualTo(401);
            assertThat(send(twoFactor, valid).reachedResource()).isTrue();
        }
    }

    @Test
    void plainHttpIsRedirectedToHttpsWhenSslIsEnabled() throws Exception {
        try (AnnotationConfigWebApplicationContext ssl = SecurityConfigTestSupport.start(NoTwoFactor.class, BASIC_MODE,
                "server.ssl.enabled=true")) {
            MockHttpServletRequest request = withBasic(request("GET", "/clients"), STAFF_USER, PASSWORD);
            request.setScheme("http");
            request.setSecure(false);
            request.setServerPort(8080);

            Exchange exchange = send(ssl, request);

            assertThat(exchange.status()).isEqualTo(302);
            assertThat(exchange.response().getRedirectedUrl()).startsWith("https://");
            assertThat(exchange.reachedResource()).isFalse();
        }
    }
}
